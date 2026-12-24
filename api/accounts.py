"""Tài khoản đăng nhập nhanh (Đợt 7): links to devices and names, merging, the account view.

An account never replaces what a group already has. It remembers which devices were in
which group (`access_tokens.account_id`), whether the person is a host there and which name
in the group is theirs (`account_links`), so a new phone can open the same groups again.
"""

from typing import Any, Dict, List, Optional

import login_providers
from api import gear, name_claims, profiles
from api.money_log import now_vn_text


def link_token(cur, account_id: int, token_row: Dict[str, Any], member_id: Optional[int] = None) -> None:
    """Tie one active group device to the account. A host device makes the account a host
    (the first host to log in "claims" the group); a member device never lowers a host."""
    group_id = int(token_row["group_id"])
    role = "owner" if token_row["role"] == "owner" else "member"
    cur.execute("UPDATE access_tokens SET account_id = ? WHERE token = ?", (account_id, token_row["token"]))
    if member_id is not None:
        cur.execute(
            "SELECT 1 FROM members WHERE id = ? AND group_id = ?",
            (member_id, group_id),
        )
        if not cur.fetchone():
            member_id = None
    # The name a host confirmed wins over whatever name this phone happens to remember.
    claim = name_claims.open_for_account(cur, group_id, account_id)
    if claim and claim["status"] == "approved":
        member_id = int(claim["member_id"])
    cur.execute("SELECT role, member_id FROM account_links WHERE account_id = ? AND group_id = ?", (account_id, group_id))
    old = cur.fetchone()
    if not old:
        cur.execute(
            "INSERT INTO account_links (account_id, group_id, role, member_id) VALUES (?, ?, ?, ?)",
            (account_id, group_id, role, member_id),
        )
        return
    new_role = "owner" if role == "owner" or old["role"] == "owner" else "member"
    cur.execute(
        "UPDATE account_links SET role = ?, member_id = COALESCE(?, member_id) WHERE account_id = ? AND group_id = ?",
        (new_role, member_id, account_id, group_id),
    )


def device_removed(cur, token_row: Dict[str, Any], actor: str = "Máy host", why: str = "Host gỡ máy khỏi nhóm") -> None:
    """A host took a device out of the group: its account leaves the group too, unless the
    same account still has another device there."""
    account_id = token_row.get("account_id")
    if not account_id:
        return
    cur.execute(
        "SELECT 1 FROM access_tokens WHERE account_id = ? AND group_id = ? AND status = 'active' AND token != ?",
        (account_id, token_row["group_id"], token_row["token"]),
    )
    if not cur.fetchone():
        cur.execute("DELETE FROM account_links WHERE account_id = ? AND group_id = ?", (account_id, token_row["group_id"]))
        # Out of the group: the name (and the account money goes to) is no longer theirs to hold.
        name_claims.close_for_account(cur, int(token_row["group_id"]), int(account_id), actor, why)


def device_role_changed(cur, token_row: Dict[str, Any], role: str) -> None:
    """Đồng host follows the account: giving or taking host rights on a logged-in device
    changes them for that person on every device."""
    account_id = token_row.get("account_id")
    if not account_id:
        return
    cur.execute(
        "UPDATE account_links SET role = ? WHERE account_id = ? AND group_id = ?",
        ("owner" if role == "owner" else "member", account_id, token_row["group_id"]),
    )
    if role != "owner":
        cur.execute(
            "UPDATE access_tokens SET role = 'member' WHERE account_id = ? AND group_id = ? AND status = 'active'",
            (account_id, token_row["group_id"]),
        )


def absorb(cur, keep: int, gone: int) -> None:
    """Merge account `gone` into `keep` (the person said yes): logins, devices, groups and
    open sessions move over; a group both had keeps the higher role and a known name."""
    if keep == gone:
        return
    cur.execute("UPDATE account_identities SET account_id = ? WHERE account_id = ?", (keep, gone))
    cur.execute("UPDATE access_tokens SET account_id = ? WHERE account_id = ?", (keep, gone))
    cur.execute("UPDATE account_sessions SET account_id = ? WHERE account_id = ?", (keep, gone))
    cur.execute("SELECT group_id, role, member_id FROM account_links WHERE account_id = ?", (gone,))
    for link in [dict(r) for r in cur.fetchall()]:
        cur.execute("SELECT role, member_id FROM account_links WHERE account_id = ? AND group_id = ?", (keep, link["group_id"]))
        mine = cur.fetchone()
        if not mine:
            cur.execute(
                "UPDATE account_links SET account_id = ? WHERE account_id = ? AND group_id = ?",
                (keep, gone, link["group_id"]),
            )
            continue
        role = "owner" if "owner" in (mine["role"], link["role"]) else "member"
        cur.execute(
            "UPDATE account_links SET role = ?, member_id = COALESCE(member_id, ?) WHERE account_id = ? AND group_id = ?",
            (role, link["member_id"], keep, link["group_id"]),
        )
    cur.execute("DELETE FROM account_links WHERE account_id = ?", (gone,))
    name_claims.account_merged(cur, keep, gone)
    profiles.account_merged(cur, keep, gone)
    gear.account_merged(cur, keep, gone, now_vn_text())
    cur.execute("UPDATE auth_merges SET into_account_id = ? WHERE into_account_id = ?", (keep, gone))
    cur.execute("DELETE FROM accounts WHERE id = ?", (gone,))


def methods(cur, account_id: int) -> List[Dict[str, str]]:
    cur.execute(
        "SELECT provider, name FROM account_identities WHERE account_id = ? ORDER BY created_at, provider",
        (account_id,),
    )
    return [
        {"provider": r["provider"], "label": login_providers.LABELS.get(r["provider"], r["provider"]), "name": r["name"]}
        for r in cur.fetchall()
    ]


def account_brief(cur, account_id: Optional[int]) -> Optional[Dict[str, Any]]:
    if not account_id:
        return None
    cur.execute("SELECT id, name FROM accounts WHERE id = ?", (account_id,))
    row = cur.fetchone()
    if not row:
        return None
    return {"id": int(row["id"]), "name": row["name"], "methods": methods(cur, int(row["id"]))}


def account_view(cur, account_id: int) -> Dict[str, Any]:
    """The account card: login methods and the groups it can open on any phone."""
    brief = account_brief(cur, account_id)
    if not brief:
        return {"account": None, "groups": []}
    cur.execute(
        """
        SELECT l.group_id, l.role, l.member_id, g.name AS group_name, m.name AS member_name
        FROM account_links l
        JOIN groups g ON g.id = l.group_id
        LEFT JOIN members m ON m.id = l.member_id AND m.group_id = l.group_id
        WHERE l.account_id = ?
        ORDER BY l.linked_at DESC
        """,
        (account_id,),
    )
    groups = [
        {
            "group_id": int(r["group_id"]),
            "name": r["group_name"],
            "role": r["role"],
            "member_id": int(r["member_id"]) if r["member_id"] and r["member_name"] is not None else None,
            "member_name": r["member_name"] or "",
        }
        for r in cur.fetchall()
    ]
    return {"account": brief, "groups": groups}
