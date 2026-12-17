"""Split static/app.js into parts small enough for Botkeep's Files upload.

Botkeep's web file manager cuts any single upload off at about 288 KB (the
copy on the server is left truncated, and the live app breaks), while
static/app.js is far bigger. When the GitHub sync is down, deploy the frontend
by uploading these parts instead (AGENTS.md section 4):

    python tools/split_app.py <out dir> [--rev HEAD] [--parts 3]

It writes app.js, app-2.js, ... and an index.html that loads them in order,
all read from git (`git show <rev>:...`) so the files have the same LF line
endings as the GitHub sync would copy.

The cuts fall only before a top-level `function` line that follows a blank
line, so each part is a run of whole top-level statements. Classic scripts
share one global scope, so the parts behave like the single file, as long as
no top-level code in an earlier part calls a function declared in a later one.
`forward_calls` reports such calls; split again with another --parts if any.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPLOAD_LIMIT = 270_000  # bytes, under the ~288 KB Botkeep cut-off
SCRIPT_TAG = re.compile(r'<script src="/static/app\.js\?v=([^"]+)"></script>')
_FUNC = re.compile(r"(?:async )?function ([A-Za-z_$][\w$]*)")


def _line_starts(lines: list[str]) -> list[int]:
    starts, pos = [], 0
    for ln in lines:
        starts.append(pos)
        pos += len((ln + "\n").encode("utf-8"))
    return starts


def split_js(text: str, parts: int) -> list[str]:
    """Cut `text` into `parts` pieces of similar size at top-level function lines."""
    lines = text.split("\n")
    starts = _line_starts(lines)
    total = len(text.encode("utf-8"))
    cands = [i for i in range(1, len(lines))
             if _FUNC.match(lines[i]) and lines[i - 1].strip() == ""]
    cuts = sorted({min(cands, key=lambda i: abs(starts[i] - total * k / parts)) for k in range(1, parts)})
    bounds = [0, *cuts, len(lines)]
    pieces = ["\n".join(lines[a:b]) + ("\n" if b < len(lines) else "") for a, b in zip(bounds, bounds[1:])]
    if "".join(pieces) != text:
        raise AssertionError("the parts do not rebuild app.js")
    return pieces


def forward_calls(pieces: list[str]) -> list[tuple[int, str, int]]:
    """Top-level code in part i that calls a function declared in a later part.

    Returns (part, name, declaring part). Function bodies, `window.x = function`
    assignments and `x.addEventListener(type, callback)` (the callback runs on the event,
    after every part has loaded) only run later, so they are skipped.
    """
    declared: dict[str, int] = {}
    for idx, piece in enumerate(pieces):
        for ln in piece.split("\n"):
            m = _FUNC.match(ln)
            if m:
                declared[m.group(1)] = idx
    found = []
    for idx, piece in enumerate(pieces):
        lines = piece.split("\n")
        i = 0
        while i < len(lines):
            ln = lines[i]
            if not ln or ln[0].isspace() or re.match(r"(async )?function |//|/\*|\*|[}\])]", ln):
                i += 1
                continue
            stmt = [ln]
            j = i + 1
            while j < len(lines) and lines[j].strip() and (lines[j][0].isspace() or lines[j][0] in "}])"):
                stmt.append(lines[j])
                j += 1
            body = "\n".join(stmt)
            later = re.match(r"window\.[\w$]+\s*=\s*(async\s+)?function\b", ln) or re.match(
                r"[\w$.]+\.addEventListener\(\s*\"[\w-]+\"\s*,\s*(async\s+)?(\([^)]*\)|[\w$]+)\s*=>", ln
            )
            if not later:
                for name in re.findall(r"\b([A-Za-z_$][\w$]*)\s*\(", body):
                    if declared.get(name, -1) > idx:
                        found.append((idx + 1, name, declared[name] + 1))
            i = j
    return found


def part_names(count: int) -> list[str]:
    return ["app.js"] + [f"app-{k}.js" for k in range(2, count + 1)]


def add_part_tags(html: str, names: list[str]) -> str:
    """Replace the single app.js script tag with one tag per part (same ?v=)."""
    m = SCRIPT_TAG.search(html)
    if not m or len(SCRIPT_TAG.findall(html)) != 1:
        raise ValueError("index.html must load /static/app.js?v=... exactly once")
    version = m.group(1)
    tags = "\n  ".join(f'<script src="/static/{n}?v={version}"></script>' for n in names)
    return html[: m.start()] + tags + html[m.end():]


def _git_show(rev: str, path: str) -> str:
    out = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT, capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--parts", type=int, default=3)
    args = ap.parse_args(argv)

    pieces = split_js(_git_show(args.rev, "static/app.js"), args.parts)
    names = part_names(len(pieces))
    too_big = [(n, len(p.encode("utf-8"))) for n, p in zip(names, pieces) if len(p.encode("utf-8")) >= UPLOAD_LIMIT]
    if too_big:
        print(f"Parts too big for the Files upload: {too_big}. Try --parts {args.parts + 1}.", file=sys.stderr)
        return 1
    calls = forward_calls(pieces)
    if calls:
        print(f"Top-level code calls functions from a later part: {calls}. Try another --parts.", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    for name, piece in zip(names, pieces):
        (args.out / name).write_bytes(piece.encode("utf-8"))
        print(f"{name}  {len(piece.encode('utf-8'))} bytes")
    html = add_part_tags(_git_show(args.rev, "static/index.html"), names)
    (args.out / "index.html").write_bytes(html.encode("utf-8"))
    print(f"index.html  loads {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
