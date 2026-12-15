"""Make the VAPID key pair for Web Push (Đợt 8.5).

    python tools/make_vapid_keys.py [path]

Writes ONE line `SMASHPAY_VAPID_PRIVATE_KEY=<base64url>` to `path` (default
~/smashpay-vapid.env), outside the repository so it can never be committed. The private key
is never printed. In Botkeep → Environment add the name SMASHPAY_VAPID_PRIVATE_KEY and paste the
part after `=` as its value (the server also accepts the whole line), restart the server, then
delete the file. The public key (safe to share) is printed so you can check the server:
GET /api/push/config must answer with the same `public_key`.

Refuses to overwrite an existing file (a new pair would cut off every phone that already
turned push on) and to write inside the repository.
"""

import argparse
import base64
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def make_pair():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    private = _b64url(key.private_numbers().private_value.to_bytes(32, "big"))
    public = _b64url(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
    return private, public


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", default=str(Path.home() / "smashpay-vapid.env"))
    args = parser.parse_args(argv)
    target = Path(args.path).expanduser().resolve()
    if REPO == target or REPO in target.parents:
        print("Không ghi khóa vào trong thư mục dự án (dễ lỡ commit). Chọn chỗ khác.", file=sys.stderr)
        return 2
    if target.exists():
        print(f"{target} đã có. Không ghi đè: khóa mới sẽ làm mọi máy đã bật báo phải bật lại.", file=sys.stderr)
        return 1
    private, public = make_pair()
    fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"SMASHPAY_VAPID_PRIVATE_KEY={private}\n")
    print(f"Đã ghi khóa riêng vào {target} (không in ra đây).")
    print(f"Khóa công khai (để đối chiếu /api/push/config): {public}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
