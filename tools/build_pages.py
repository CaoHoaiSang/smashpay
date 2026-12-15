"""Build the static guide site for GitHub Pages (https://caohoaisang.github.io/smashpay/).

Why: Botkeep's proxy adds "X-Robots-Tag: noindex" to every response on *.bot-keep.xyz, so
Google will not index /vot-cau-long and /luat-cau-long-3x15 there. GitHub Pages has no such
header. The pages are the same HTML as seo_pages.py, with absolute links (guides stay on
GitHub Pages, every app button opens the app on Botkeep) and no shop links: a GitHub Pages
site should not be a storefront.

Usage:
    python tools/build_pages.py OUT_DIR [--google-file google0123456789abcdef.html]

OUT_DIR is emptied first (only if it looks like a previous build). The result is published
on the orphan branch gh-pages (see AGENTS.md); main never contains it.
"""

import argparse
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from advisor import load_catalog  # noqa: E402
from seo_pages import landing_page, racket_guide, rules_3x15, sitemap_xml  # noqa: E402

SITE_URL = "https://caohoaisang.github.io/smashpay"
APP_URL = "https://smashpay.bot-keep.xyz"

LINKS = {
    "home": SITE_URL + "/",
    "app": APP_URL + "/",
    "advisor": APP_URL + "/#tu-van-vot",
    "rules_app": APP_URL + "/#luat",
    "racket": SITE_URL + "/vot-cau-long/",
    "rules": SITE_URL + "/luat-cau-long-3x15/",
    "privacy": APP_URL + "/quyen-rieng-tu",
    "terms": APP_URL + "/dieu-khoan",
    "favicon": SITE_URL + "/favicon.svg",
}
PAGES = ("/", "/vot-cau-long/", "/luat-cau-long-3x15/")
GOOGLE_FILE = re.compile(r"^google[0-9a-f]{16}\.html$")
MARKER = ".smashpay-pages"


def build(out: Path, google_file: str = "", today: str = "") -> list:
    """Write the site into out and return the relative paths written."""
    if google_file and not GOOGLE_FILE.match(google_file):
        raise ValueError("google file must look like google0123456789abcdef.html")
    if out.exists() and any(out.iterdir()):
        if not (out / MARKER).exists():
            raise ValueError(f"{out} is not empty and is not a previous build; refusing to wipe it")
        for child in out.iterdir():
            if child.name == ".git":
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    out.mkdir(parents=True, exist_ok=True)

    catalog = load_catalog()
    files = {
        "index.html": landing_page(SITE_URL, LINKS, len(catalog.get("rackets", []))),
        "vot-cau-long/index.html": racket_guide(catalog, SITE_URL, links=LINKS, shop=False, path="/vot-cau-long/"),
        "luat-cau-long-3x15/index.html": rules_3x15(SITE_URL, links=LINKS, path="/luat-cau-long-3x15/"),
        "sitemap.xml": sitemap_xml(SITE_URL, today or date.today().isoformat(), PAGES),
        ".nojekyll": "",
        MARKER: "Built by tools/build_pages.py from the SmashPay repo (branch main).\n",
    }
    if google_file:
        # Search Console "HTML file" verification: the file must stay published.
        files[google_file] = f"google-site-verification: {google_file}"
    for rel, text in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    shutil.copyfile(ROOT / "static" / "favicon.svg", out / "favicon.svg")
    return sorted([*files, "favicon.svg"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--google-file", default="", help="Search Console verification file name")
    args = parser.parse_args()
    for rel in build(args.out, args.google_file):
        print(rel)


if __name__ == "__main__":
    main()
