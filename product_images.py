"""Ảnh thật của sản phẩm trong Tư vấn (19/12/2026, chủ web: "lấy hình ảnh thật của sản phẩm",
phương án B) — pure functions, no network.

Where the photos come from: only the brand's own site (advisor_feed.is_official: the site's name is
the brand's), never a shop or a marketplace. Each brand's site lists its products in its sitemap
(the file a site publishes for search engines): page address, product name and, on most sites,
the product photo. IMAGE_SITES names the sitemap of each brand that has one we can read.

- parse_sitemap(): the products of a sitemap (page, photo, name) and the sub-sitemaps it points to.
- match(): which of those products is this model. Strict on purpose: every word and number of the
  model must be there, and any other word must be a harmless one (colour, "set", men / women,
  generic shop words). "Astrox 88D Pro" never takes the photo of "Astrox 88D Game", and a racket
  never takes the photo of a shirt with the same name. No match = no photo, the app's drawing stays.
- small_url(): a smaller copy where the brand's own image server makes one (Shopify: width=).
- clean_png() / clean_webp(): drop text and EXIF chunks; image_kind(): what the bytes really are.

The photo stays the brand's: the app shows "Ảnh: <hãng>" with a link to the brand's page, keeps a
small copy on our server (players' phones never call the brand's site), and the owner removes a
photo or a whole brand in /quan-tri when a brand asks (api/advisor_images.py).
"""

import html as html_lib
import re
import struct
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

# Brand -> its own site's sitemap. Checked 19/12/2026 from this machine: robots.txt lets anyone
# read these, and the products listed there carry the brand's photo (or the page has one).
IMAGE_SITES: Dict[str, Tuple[str, ...]] = {
    "Yonex": ("https://www.yonex.com/sitemap.xml",),
    "Victor": ("https://www.victorsport.com/sitemap.xml",),
    "Babolat": ("https://babolat.com.vn/sitemap_index.xml",),
    "RSL": ("https://rslbadminton.com/sitemap.xml",),
    "Venson (VS)": ("https://venson.vn/wp-sitemap.xml",),
    # Li-Ning Sport Vietnam, Hải Long: the brand's representative here (25/12/2026, found by the
    # owner). Its terms do not forbid using the photos (the licensee's shop in India does).
    "Li-Ning": ("https://lining.com.vn/sitemap.xml",),
    # Kizuna Canada, the brand's own site there; no rule against using the photos (25/12/2026).
    "Kizuna": ("https://www.kizunabadminton.com/sitemap.xml",),
}
# A brand site whose sitemap has no photos, but whose list pages show each product with its photo
# and name (25/12/2026; robots.txt lets anyone read them). Read once a week like a sitemap.
IMAGE_LISTS: Dict[str, Tuple[str, ...]] = {
    "Kumpoo": (
        "https://kumpoo.vn/vot-cau-long.html",
        "https://kumpoo.vn/vot-cau-long/trang-2.html",
        "https://kumpoo.vn/vot-cau-long/trang-3.html",
        "https://kumpoo.vn/vot-cau-long/trang-4.html",
        "https://kumpoo.vn/giay-kumpoo.html",
        "https://kumpoo.vn/giay-kumpoo/trang-2.html",
        "https://kumpoo.vn/cuoc.html",
    ),
}
# The image server a brand's own site uses, by brand: Victor keeps every product photo here, and
# the "photo on the brand's own site" rule of 20/12/2026 had been refusing all of them.
PHOTO_HOSTS: Dict[str, Tuple[str, ...]] = {"Victor": ("dkjulgymkya8y.cloudfront.net",)}
# A shop platform keeps the photos of all its shops on one server: only the brand's own folder.
PHOTO_FOLDERS: Dict[str, Tuple[str, ...]] = {
    "Li-Ning": ("https://cdn.hstatic.net/products/1000312752/", "https://product.hstatic.net/1000312752/"),
    "Kizuna": ("https://images.squarespace-cdn.com/content/v1/6845dacc194d670e2c6f7ec6/",),
}
# A site whose sitemap also lists its stories: only addresses with this in them are products
# (kizunabadminton.com/z65-premium opens with a photo of a shop, ".../p/z65-premium" with the string).
PRODUCT_PAGES: Dict[str, str] = {"Kizuna": "/p/"}
# READ THE SITE'S TERMS BEFORE ADDING A BRAND (25/12/2026). These say in writing that their photos
# may not be used on another site without their permission, so no photo of theirs is looked for or
# shown, whatever page it is found on:
# - Mizuno (vnm.mizuno.com/en/pages/terms-and-conditions, "Copyright" and "Links")
# - Gosen (gosensports.com/dieu-khoan-su-dung, "bản quyền")
# - Apacs (apacssports.com.my/terms-and-conditions, "Site access")
# A brand leaves this set when it says yes in writing.
PHOTO_FORBIDDEN = frozenset({"Mizuno", "Gosen", "Apacs"})
# No photo for Asics, Kawasaki and the Vietnamese shuttle makers (Hải Yến, Ba Sao, Lê Quang,
# Thành Công, Vina Star, VBCS, Cầu 88): no site of their own that we could find.


def photo_brands() -> set:
    return (set(IMAGE_SITES) | set(IMAGE_LISTS)) - PHOTO_FORBIDDEN


def photo_roots(brand: str) -> Tuple[str, ...]:
    return tuple(IMAGE_SITES.get(brand, ())) + tuple(IMAGE_LISTS.get(brand, ()))


# The same word written two ways by the brand itself (its site says "THRUSTER HMR LIGHT", shops
# and boxes "Thruster Hammer Light"), and words of a series name one of the two leaves out.
SAME_WORDS: Dict[str, Dict[str, str]] = {
    "Victor": {"ars": "auraspeed", "hmr": "hammer", "dx": "drivex"},
    # The Chinese series names, in letters or translated, next to the names on the frame.
    "Li-Ning": {
        "thunder": "axforce", "zhanji": "halbertec", "fengying": "bladex", "loong": "dragon", "windstom": "windstorm",
        "ii": "2", "iii": "3", "bule": "blue",
    },
}
SAME_EVERYWHERE = {"mens": "men", "womens": "women"}  # "SUBAXIA GT (MENS)" = "Subaxia GT Men"
SERIES_WORDS: Dict[str, set] = {"Kumpoo": {"power", "control"}}
# Yonex writes the version of its entry rackets as a word on its site and a letter on the frame:
# "Nanoflare 001A" = "NANOFLARE 001 ABILITY".
_YONEX_VERSION = re.compile(r"(?i)\b(0\d{1,2})\s*([acf])\b")
_YONEX_VERSIONS = {"a": "ability", "c": "clear", "f": "feel"}
# Li-Ning Việt Nam: "(Khung vợt)" = sold without strings, "P-AYPV039-4V" = the item code, and the
# Roman numerals written as one character ("SAGA Ⅲ PRO").
_LINING_NOISE = re.compile(r"(?i)\(?\s*khung vợt\s*\)?|\b(?:P-?)?A[A-Z]{3}\d{3}(?:-\d+[A-Z]?)?\b")
_ROMAN = {"Ⅱ": "2", "Ⅲ": "3", "Ⅳ": "4", "Ⅴ": "5"}
# Colour names only this brand uses.
COLOUR_WORDS: Dict[str, set] = {"Li-Ning": {"cold", "sandalwood", "twilight", "golden", "aquarius"}}


def _spell_out(brand: str, text: Any) -> str:
    text = str(text or "")
    if brand == "Yonex":
        return _YONEX_VERSION.sub(lambda m: f"{m.group(1)} {_YONEX_VERSIONS[m.group(2).lower()]}", text)
    if brand == "Li-Ning":
        for sign, digit in _ROMAN.items():
            text = text.replace(sign, digit)
        # A name that is only the item code says nothing (the slug would then decide): left empty.
        return _LINING_NOISE.sub(" ", text)
    return text


def _same(brand: str, words: List[str]) -> List[str]:
    same, series = {**SAME_EVERYWHERE, **SAME_WORDS.get(brand, {})}, SERIES_WORDS.get(brand, set())
    return [same.get(w, w) for w in words if w not in series]

KIND_WORDS = {
    "racket": {"racket", "racquet", "racquets", "rackets", "vot"},
    "string": {"string", "strings", "cuoc", "dan"},
    "shoe": {"shoe", "shoes", "giay", "footwear"},
    "shuttle": {"shuttle", "shuttles", "shuttlecock", "shuttlecocks", "feather", "ong", "qua"},
}
# Things that share a model's name but are not the product (a T-shirt "Astrox 88D Pro").
OTHER_THINGS = {
    "shirt", "tshirt", "tee", "polo", "jacket", "hoodie", "shorts", "short", "skirt", "pants", "dress",
    "sock", "socks", "bag", "backpack", "case", "cover", "grip", "grips", "towel", "cap", "visor",
    "sticker", "keychain", "keyring", "wristband", "headband", "merchandise", "bottle", "insole",
    "insoles", "ao", "quan", "tui", "balo", "tat", "mu", "frame", "khung", "replica", "poster", "mini",
}
# Words a product name may carry beside the model without being another model.
HARMLESS = {
    "set", "pack", "box", "men", "mens", "man", "women", "womens", "woman", "ladies", "lady", "unisex",
    "nam", "nu", "badminton", "cau", "long", "the", "thao", "new", "moi", "limited",
    "edition", "ver", "version", "color", "colour", "mau", "and", "for", "of", "with", "strung",
    "unstrung", "collection", "gen", "generation", "nd", "rd", "st", "th",
    "white", "black", "red", "blue", "navy", "green", "yellow", "orange", "pink", "purple", "grey",
    "gray", "silver", "gold", "beige", "brown", "lime", "mint", "cyan", "aqua", "turquoise", "violet",
    "lavender", "coral", "cream", "ivory", "khaki", "olive", "maroon", "crimson", "matte", "metallic",
    "bright", "pastel", "sky", "royal", "deep", "neon", "clear", "trang", "den", "do",
    "xanh", "vang", "tim", "hong", "cam", "xam", "bac", "nhat", "dam", "ngoc", "reu", "duong",
    "kurenai", "va", "ex", "single", "tube", "dozen",
}
# Letters that name a model, never a colour code (Yonex 65Z, 100ZZ, Victor X…).
MODEL_LETTERS = {"z", "zz", "x", "xx"}
# Words every product of a kind carries at a brand (Yonex shoes are all "Power Cushion …").
KIND_HARMLESS = {"shoe": {"power", "cushion"}}
# Words every product of a brand carries on its site ("Online Store - Z65 Premium").
BRAND_HARMLESS: Dict[str, set] = {"Kizuna": {"premium", "online", "store"}}


def fold_words(text: Any) -> List[str]:
    """Lower case words without Vietnamese marks; letters and digits split apart ("88D" ->
    "88", "d"; "BG65" -> "bg", "65"); weights (4U) and years dropped."""
    raw = unicodedata.normalize("NFD", html_lib.unescape(str(text or ""))).replace("đ", "d").replace("Đ", "D")
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn").lower()
    raw = re.sub(r"[^0-9a-z\u0080-\uffff]+", " ", raw)  # separators ("-", "/", "_"…) first
    raw = re.sub(r"\b[2-7]u\b", " ", raw)
    raw = re.sub(r"\bchinh hang\b", " ", raw)  # "chính hãng" = genuine, not a model word
    raw = re.sub(r"\b(?:19|20)\d\d\b", " ", raw)
    raw = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", raw)
    # Letters of another script (Victor "P9200夯") stay a word of their own: never a harmless one.
    raw = re.sub(r"[^\x00-\x7f]+", lambda m: " ?" + str(len(m.group())) + " ", raw)
    return [w for w in re.split(r"[^a-z0-9?]+", raw) if w]


def model_words(model: Any) -> List[str]:
    """The words that make the model: what is in brackets is a note (year, code), not the name."""
    text = re.sub(r"\([^)]*\)", " ", str(model or ""))
    return fold_words(text)


_VARIANTS = re.compile(r"^(.*\S)\s*\(([A-Za-z]{2,5}(?:\s*/\s*[A-Za-z]{2,5})+)\)\s*$")


def model_variants(model: Any) -> List[str]:
    """"P9200 (cHP / NTD)" is sold as P9200cHP and P9200NTD: a photo of either is that product.
    Any other note in brackets (a year, a use) names no variant."""
    m = _VARIANTS.match(str(model or ""))
    return [m.group(1) + code.strip() for code in m.group(2).split("/")] if m else [str(model or "")]


def _brand_words(brand: str, aliases: Iterable[str]) -> set:
    out = set(fold_words(brand))
    for a in aliases:
        out.update(fold_words(a))
    return out


def _slug(url: str) -> str:
    path = urlparse(url).path.rstrip("/")
    last = path.rsplit("/", 1)[-1]
    return re.sub(r"\.(?:html?|php|aspx?)$", "", last)


def match(brand: str, model: str, kind: str, entries: List[Dict[str, str]], aliases: Iterable[str] = ()) -> Optional[Dict[str, str]]:
    """The entry of the brand's sitemap that is this model, or None. An entry: {page, image?,
    title?}. Best = fewest extra words; ties keep the sitemap's order."""
    for name in model_variants(model):
        hit = _match(brand, name, kind, entries, aliases)
        if hit:
            return hit
    return None


def _match(brand: str, model: str, kind: str, entries: List[Dict[str, str]], aliases: Iterable[str]) -> Optional[Dict[str, str]]:
    want = _same(brand, [w for w in model_words(_spell_out(brand, model)) if w not in _brand_words(brand, aliases)])
    if not want:
        return None
    brand_w = _brand_words(brand, aliases)
    allowed = HARMLESS | KIND_WORDS.get(kind, set()) | KIND_HARMLESS.get(kind, set()) | COLOUR_WORDS.get(brand, set()) | BRAND_HARMLESS.get(brand, set()) | brand_w
    foreign = OTHER_THINGS | set().union(*(v for k, v in KIND_WORDS.items() if k != kind)) - KIND_WORDS.get(kind, set())
    best, best_extra = None, 99
    for entry in entries:
        for text in (entry.get("title") or "", _slug(entry.get("page") or "")):
            words = _same(brand, fold_words(_spell_out(brand, text)))
            if not words or any(w in foreign for w in words):
                continue
            if any(w not in words for w in want):
                continue
            extra = [w for w in words if w not in want]
            ok = True
            for w in extra:
                if w in allowed:
                    continue
                if len(w) == 1 and w.isalpha() and w not in MODEL_LETTERS:
                    continue  # a colour code (Victor "JETSPEED S 12 II R")
                ok = False
                break
            if ok and len(extra) < best_extra:
                best, best_extra = entry, len(extra)
            break  # the title decides when there is one; the address only when there is none
    return best


_URL_BLOCK = re.compile(r"(?is)<url>(.*?)</url>")
_SITEMAP_BLOCK = re.compile(r"(?is)<sitemap>\s*<loc>\s*([^<\s]+)\s*</loc>")
_LOC = re.compile(r"(?is)<loc>\s*([^<\s]+)\s*</loc>")
_IMG = re.compile(r"(?is)<image:image>(.*?)</image:image>")
_IMG_LOC = re.compile(r"(?is)<image:loc>\s*([^<\s]+)\s*</image:loc>")
_IMG_TITLE = re.compile(r"(?is)<image:title>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</image:title>")


def parse_sitemap(xml: str) -> Tuple[List[str], List[Dict[str, str]]]:
    """(sub-sitemaps, products). Only https addresses are kept."""
    subs = [html_lib.unescape(u) for u in _SITEMAP_BLOCK.findall(xml or "")]
    entries = []
    for block in _URL_BLOCK.findall(xml or ""):
        loc = _LOC.search(re.sub(r"(?is)<image:image>.*?</image:image>", " ", block))
        if not loc:
            continue
        page = html_lib.unescape(loc.group(1))
        entry = {"page": page}
        img = _IMG.search(block)
        if img:
            src = _IMG_LOC.search(img.group(1))
            title = _IMG_TITLE.search(img.group(1))
            if src:
                entry["image"] = html_lib.unescape(src.group(1))
            if title:
                entry["title"] = html_lib.unescape(re.sub(r"\s+", " ", title.group(1))).strip()[:160]
        if page.startswith("https://") and (not entry.get("image") or entry["image"].startswith("https://")):
            entries.append(entry)
    return [u for u in subs if u.startswith("https://")], entries


def product_sitemaps(subs: List[str]) -> List[str]:
    """The sub-sitemaps that list products (Shopify sitemap_products_N, WordPress / WooCommerce
    product-sitemap / wp-sitemap-posts-product-N, Victor sitemap_products)."""
    out = []
    for u in subs:
        path = urlparse(u).path.lower()
        if "product" in path and not any(x in path for x in ("product_cat", "product_tag", "product-cat", "product-tag", "categor")):
            out.append(u)
    return out


_LINK = re.compile(r"""(?is)<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""")
_IMG_TAG = re.compile(r"(?is)<img\b[^>]*>")


def _attr(tag: str, name: str) -> str:
    m = re.search(rf"""(?is)(?<![\w-]){name}\s*=\s*["']([^"']*)["']""", tag)
    return html_lib.unescape(m.group(1)).strip() if m else ""


def parse_list(html: str, base: str) -> List[Dict[str, str]]:
    """The products of a list page: every link that wraps a photo with a name (its alt, else the
    text of the link). Only https addresses; the page decides nothing else (match() is strict)."""
    entries, seen = [], set()
    for href, inside in _LINK.findall(html or ""):
        img = _IMG_TAG.search(inside)
        if not img:
            continue
        src = _attr(img.group(), "data-src") or _attr(img.group(), "src")  # lazy pages keep it in data-src
        title = _attr(img.group(), "alt") or html_lib.unescape(re.sub(r"<[^>]+>", " ", inside))
        title = re.sub(r"\s+", " ", title).strip()[:160]
        page, image = urljoin(base, html_lib.unescape(href.strip())), urljoin(base, src)
        if src and title and page.startswith("https://") and image.startswith("https://") and (page, image) not in seen:
            seen.add((page, image))
            entries.append({"page": page, "image": image, "title": title})
    return entries


_OG = re.compile(r"""(?is)<meta\b[^>]*?(?:property|name)\s*=\s*["']og:image(?::secure_url)?["'][^>]*>""")
_CONTENT = re.compile(r"""(?is)\bcontent\s*=\s*["']([^"']+)["']""")
_TITLE = re.compile(r"(?is)<title[^>]*>(.*?)</title>")


def page_image(html: str, base: str) -> str:
    """og:image of a product page (https only)."""
    for tag in _OG.findall(html or ""):
        m = _CONTENT.search(tag)
        if m:
            url = html_lib.unescape(m.group(1).strip())
            if url.startswith("//"):
                url = "https:" + url
            if url.startswith("http://"):
                url = "https://" + url[7:]
            if url.startswith("https://"):
                return url
    return ""


def page_title(html: str) -> str:
    m = _TITLE.search(html or "")
    return html_lib.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:160] if m else ""


SMALL_WIDTH = 480
BIG_WIDTH = 1600  # the copy the player zooms into ("Soi ảnh", 25/12/2026)


def _haravan(url: str, size: str) -> str:
    """The copy Haravan's server makes ("…_large.jpg" = 480 px); '' when it is not that server."""
    if not (urlparse(url).hostname or "").endswith(".hstatic.net"):
        return ""
    return re.sub(r"(?i)\.(jpe?g|png|webp)$", rf"_{size}.\1", url)


def _shopify_width(url: str, width: int) -> str:
    parsed = urlparse(url)
    if parsed.hostname != "cdn.shopify.com" and "/cdn/shop/" not in parsed.path:
        return ""
    query = [(k, v) for k, v in parse_qsl(parsed.query) if k not in ("width", "height", "crop")]
    return urlunparse(parsed._replace(query=urlencode(query + [("width", str(width))])))


def small_url(url: str) -> str:
    """A smaller copy when the image server makes one on request (Shopify CDN and stores)."""
    return _shopify_width(url, SMALL_WIDTH) or _haravan(url, "large") or url


def big_url(url: str) -> str:
    """The copy to zoom into, '' when the site has only the one photo (then that one is used)."""
    if "/uploads/.thumbs/" in url:  # kumpoo.vn: the list shows a 600 px copy of the photo
        return url.replace("/uploads/.thumbs/", "/uploads/", 1)
    return _shopify_width(url, BIG_WIDTH) or (url if _haravan(url, "large") else "")


def image_kind(raw: bytes) -> str:
    """'jpeg' / 'png' / 'webp' from the bytes themselves, else ''. (No SVG / GIF / anything else.)"""
    if raw[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return ""


MAX_SIDE = 4096
_PNG_KEEP = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT", b"bKGD", b"pHYs"}


def clean_png(raw: bytes) -> Tuple[bytes, int, int]:
    """A PNG without its text / EXIF / time chunks, plus its size. ValueError if not a PNG."""
    if image_kind(raw) != "png" or len(raw) < 33:
        raise ValueError("not a png")
    out, i = bytearray(raw[:8]), 8
    width = height = 0
    while i + 12 <= len(raw):
        length = struct.unpack(">I", raw[i : i + 4])[0]
        ctype = raw[i + 4 : i + 8]
        end = i + 12 + length
        if end > len(raw):
            raise ValueError("truncated")
        if ctype == b"IHDR":
            width, height = struct.unpack(">II", raw[i + 8 : i + 16])
        if ctype in _PNG_KEEP:
            out += raw[i:end]
        i = end
        if ctype == b"IEND":
            break
    if not out.endswith(b"IEND\xaeB`\x82") or not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
        raise ValueError("bad png")
    return bytes(out), width, height


def clean_webp(raw: bytes) -> Tuple[bytes, int, int]:
    """A WebP without EXIF / XMP chunks (and their flags), plus its size. ValueError otherwise."""
    if image_kind(raw) != "webp" or len(raw) < 30:
        raise ValueError("not a webp")
    total = struct.unpack("<I", raw[4:8])[0] + 8
    if total > len(raw):
        raise ValueError("truncated")
    chunks, i = [], 12
    width = height = 0
    while i + 8 <= total:
        ctype = raw[i : i + 4]
        size = struct.unpack("<I", raw[i + 4 : i + 8])[0]
        end = i + 8 + size + (size & 1)
        if i + 8 + size > total:
            raise ValueError("truncated")
        data = bytearray(raw[i + 8 : i + 8 + size])
        if ctype == b"VP8X" and size >= 10:
            data[0] &= ~0x0C & 0xFF  # no EXIF, no XMP
            width = 1 + int.from_bytes(data[4:7], "little")
            height = 1 + int.from_bytes(data[7:10], "little")
        elif ctype == b"VP8 " and size >= 10 and not width:
            width = struct.unpack("<H", data[6:8])[0] & 0x3FFF
            height = struct.unpack("<H", data[8:10])[0] & 0x3FFF
        elif ctype == b"VP8L" and size >= 5 and not width:
            bits = int.from_bytes(data[1:5], "little")
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
        if ctype not in (b"EXIF", b"XMP "):
            chunks.append(ctype + struct.pack("<I", size) + bytes(data) + (b"\x00" if size & 1 else b""))
        i = end
    body = b"WEBP" + b"".join(chunks)
    if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
        raise ValueError("bad webp")
    return b"RIFF" + struct.pack("<I", len(body)) + body, width, height


def credit(brand: str) -> str:
    return f"Ảnh: {brand}"
