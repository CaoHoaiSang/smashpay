"""Lịch của sân (đợt 3, mẫu ST7, 20/12/2026): read a court's booking schedule from .xlsx / .csv
(Google Sheets export or a file the court uploads) and keep only which court-hours are free.

Pure, standard library only (written with Grok, reviewed). Cells hold customers' names and phone
numbers: nothing returned here carries any cell text except court labels and hour headers.
Safety: zip entry / size / ratio limits, no DTD or entity in any XML part (and no UTF-16 parts,
which could hide one), merged ranges clamped to the sheet limits, work bounded by the cells that
exist (not by the sheet's declared size)."""

from __future__ import annotations

import csv
import datetime
import io
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from typing import Any

# --- limits ---
_MAX_ZIP_ENTRIES = 300
_MAX_UNCOMPRESSED_TOTAL = 20 * 1024 * 1024
_MAX_PART_SIZE = 8 * 1024 * 1024
_MAX_RATIO = 200
_RATIO_MIN_SIZE = 1 * 1024 * 1024
_MAX_ROWS = 5000
_MAX_COLS = 200
_MAX_CSV_SIZE = 2 * 1024 * 1024
_MAX_MERGED_CELLS = 200_000
_MAX_CELLS = 200_000

FREE_WORDS = {"", "trong", "san trong", "con", "con trong", "free", "-", "—", "0"}

_SHEET_ID_RE = re.compile(
    r"^https://docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]{20,80})(?:/|$|\?|#)"
)
_GID_RE = re.compile(r"(?:[?#&]gid=)(\d+)")
_CELL_REF_RE = re.compile(r"^([A-Za-z]+)(\d+)$")
_DATE_RE = re.compile(
    r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{2,4}))?(?!\d)"
)

# Built-in Excel formats that are dates or times.
_BUILTIN_TIME_FMTS = set(range(14, 23)) | {45, 46, 47}


class SheetError(Exception):
    """Lỗi đọc lịch; thông báo tiếng Việt, an toàn để hiện cho chủ sân."""


def sheet_link(url: str) -> tuple[str, str] | None:
    """Parse a Google Sheets URL into (sheet_id, gid) or None."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    # Published /d/e/2PACX-... and /spreadsheets/u/0/ are rejected by the regex.
    m = _SHEET_ID_RE.match(url)
    if not m:
        return None
    sheet_id = m.group(1)
    gm = _GID_RE.search(url)
    gid = gm.group(1) if gm else "0"
    return (sheet_id, gid)


def export_url(sheet_id: str, gid: str) -> str:
    return (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        f"/export?format=xlsx&gid={gid}"
    )


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def _fold(text: str) -> str:
    """Lowercase, strip, drop Vietnamese accents."""
    if text is None:
        return ""
    s = str(text).strip().lower().replace("đ", "d")
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")


def _cell_text(sheet: dict, row: int, col: int) -> str:
    cell = sheet.get("cells", {}).get((row, col))
    if not cell:
        return ""
    return str(cell.get("text") or "")


def _cell_filled(sheet: dict, row: int, col: int) -> bool:
    cell = sheet.get("cells", {}).get((row, col))
    if not cell:
        return False
    return bool(cell.get("filled"))


def _sheet_extent(sheet: dict) -> tuple[int, int]:
    max_r, max_c = -1, -1
    for (r, c) in sheet.get("cells", {}):
        if 0 <= r < _MAX_ROWS and 0 <= c < _MAX_COLS:
            if r > max_r:
                max_r = r
            if c > max_c:
                max_c = c
    return max_r, max_c


# ---------------------------------------------------------------------------
# XLSX reading
# ---------------------------------------------------------------------------

def _fail(msg: str = "File không đọc được.") -> None:
    raise SheetError(msg)


def _zip_namelist_map(zf: zipfile.ZipFile) -> dict[str, str]:
    """Map lowercase path -> actual zip name."""
    return {n.replace("\\", "/").lower(): n for n in zf.namelist()}


def _check_zip_safety(zf: zipfile.ZipFile) -> None:
    infos = zf.infolist()
    if len(infos) > _MAX_ZIP_ENTRIES:
        _fail()
    total = 0
    for info in infos:
        size = info.file_size
        if size > _MAX_PART_SIZE:
            _fail()
        total += size
        if total > _MAX_UNCOMPRESSED_TOTAL:
            _fail()
        compressed = info.compress_size
        if size > _RATIO_MIN_SIZE:
            if compressed <= 0 or (size / compressed) > _MAX_RATIO:
                _fail()


def _read_zip_part(zf: zipfile.ZipFile, names: dict[str, str], path: str) -> bytes:
    key = path.replace("\\", "/").lstrip("/").lower()
    actual = names.get(key)
    if actual is None:
        _fail()
    info = zf.getinfo(actual)
    if info.file_size > _MAX_PART_SIZE:
        _fail()
    data = zf.read(actual)
    if len(data) > _MAX_PART_SIZE:
        _fail()
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        _fail()
    return data


def _parse_xml(data: bytes) -> ET.Element:
    # NUL bytes = UTF-16 / UTF-32, where "<!DOCTYPE" would not show as these bytes.
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data or b"\x00" in data:
        _fail()
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        _fail()
    _strip_ns(root)
    return root


def _strip_ns(elem: ET.Element) -> None:
    for e in elem.iter():
        if isinstance(e.tag, str) and e.tag.startswith("{"):
            e.tag = e.tag.split("}", 1)[1]
        if e.attrib:
            cleaned = {}
            for k, v in e.attrib.items():
                if k.startswith("{"):
                    k = k.split("}", 1)[1]
                elif ":" in k:
                    k = k.split(":", 1)[1]
                cleaned[k] = v
            e.attrib = cleaned


def _col_row_from_ref(ref: str) -> tuple[int, int] | None:
    if not ref:
        return None
    m = _CELL_REF_RE.match(ref.strip())
    if not m:
        return None
    letters, row_s = m.group(1), m.group(2)
    col = 0
    for ch in letters.upper():
        col = col * 26 + (ord(ch) - 64)
    col -= 1
    row = int(row_s) - 1
    if row < 0 or col < 0:
        return None
    return row, col


def _parse_range(ref: str) -> tuple[int, int, int, int] | None:
    if not ref or ":" not in ref:
        one = _col_row_from_ref(ref or "")
        if one is None:
            return None
        r, c = one
        return r, c, r, c
    a, b = ref.split(":", 1)
    pa, pb = _col_row_from_ref(a), _col_row_from_ref(b)
    if pa is None or pb is None:
        return None
    r1, c1 = pa
    r2, c2 = pb
    return min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2)


def _local_texts(elem: ET.Element) -> str:
    """Concatenate <t> text, skipping phonetic rPh runs."""
    parts: list[str] = []

    def walk(node: ET.Element, in_rph: bool) -> None:
        tag = node.tag
        now_rph = in_rph or tag == "rPh"
        if tag == "t" and not now_rph:
            parts.append(node.text or "")
        for child in list(node):
            walk(child, now_rph)

    walk(elem, False)
    return "".join(parts)


def _load_shared_strings(zf: zipfile.ZipFile, names: dict[str, str]) -> list[str]:
    key = "xl/sharedstrings.xml"
    if key not in names:
        return []
    root = _parse_xml(_read_zip_part(zf, names, key))
    out: list[str] = []
    for si in root.findall("si"):
        out.append(_local_texts(si))
    return out


def _is_time_format(fmt: str) -> bool:
    if not fmt:
        return False
    # Drop quoted literals and colour/locale brackets.
    cleaned = re.sub(r'"[^"]*"', "", fmt)
    cleaned = re.sub(r"\[[^\]]*\]", "", cleaned)
    cleaned = cleaned.lower()
    return any(tok in cleaned for tok in ("h", "s", "am/pm", "yy", "dd", "d", "m"))


def _rgb_is_white(rgb: str) -> bool:
    hexpart = re.sub(r"[^0-9A-Fa-f]", "", rgb or "")
    if len(hexpart) >= 6:
        hexpart = hexpart[-6:]
    return hexpart.upper() == "FFFFFF"


def _color_is_white(color_el: ET.Element | None) -> bool:
    if color_el is None:
        return False
    rgb = color_el.attrib.get("rgb")
    if rgb:
        return _rgb_is_white(rgb)
    theme = color_el.attrib.get("theme")
    if theme is not None:
        try:
            # theme 0 = lt1 = white
            return int(theme) == 0
        except ValueError:
            return False
    indexed = color_el.attrib.get("indexed")
    if indexed is not None:
        try:
            idx = int(indexed)
        except ValueError:
            return False
        # 9 = white, 64 = system (treat as not a booking colour)
        return idx in (9, 64)
    return False


def _load_styles(
    zf: zipfile.ZipFile, names: dict[str, str]
) -> tuple[list[bool], list[bool]]:
    """Return (xf_is_filled, xf_is_time_format) lists indexed by cell style."""
    filled_flags = [False]
    time_flags = [False]
    if "xl/styles.xml" not in names:
        return filled_flags, time_flags
    root = _parse_xml(_read_zip_part(zf, names, "xl/styles.xml"))

    custom_fmts: dict[int, str] = {}
    num_fmts = root.find("numFmts")
    if num_fmts is not None:
        for nf in num_fmts.findall("numFmt"):
            try:
                fid = int(nf.attrib.get("numFmtId", "-1"))
            except ValueError:
                continue
            custom_fmts[fid] = nf.attrib.get("formatCode", "")

    fills_el = root.find("fills")
    fill_solid: list[bool] = []
    if fills_el is not None:
        for fill in fills_el.findall("fill"):
            pf = fill.find("patternFill")
            is_filled = False
            if pf is not None and (pf.attrib.get("patternType") or "").lower() == "solid":
                fg = pf.find("fgColor")
                if fg is None:
                    # Solid fill with no colour: treat as coloured.
                    is_filled = True
                else:
                    is_filled = not _color_is_white(fg)
            fill_solid.append(is_filled)
    if not fill_solid:
        fill_solid = [False]

    xfs_el = root.find("cellXfs")
    filled_flags = []
    time_flags = []
    if xfs_el is not None:
        for xf in xfs_el.findall("xf"):
            try:
                fill_id = int(xf.attrib.get("fillId", "0"))
            except ValueError:
                fill_id = 0
            is_filled = fill_solid[fill_id] if 0 <= fill_id < len(fill_solid) else False
            filled_flags.append(is_filled)
            try:
                num_id = int(xf.attrib.get("numFmtId", "0"))
            except ValueError:
                num_id = 0
            if num_id in custom_fmts:
                is_time = _is_time_format(custom_fmts[num_id])
            else:
                is_time = num_id in _BUILTIN_TIME_FMTS
            time_flags.append(is_time)
    if not filled_flags:
        filled_flags = [False]
        time_flags = [False]
    return filled_flags, time_flags


def _minutes_to_hhmm(total_minutes: int) -> str:
    total_minutes = total_minutes % (24 * 60)
    h, m = divmod(total_minutes, 60)
    return f"{h:02d}:{m:02d}"


def _number_to_text(raw: str, is_time_fmt: bool) -> str:
    try:
        val = float(raw)
    except ValueError:
        return raw
    # Fraction of a day, or an explicit time/date format.
    # Keep literal 0 as "0" unless the format is a time (FREE_WORDS includes "0").
    if is_time_fmt or (0 < val < 1):
        frac = val % 1.0
        minutes = int(round(frac * 24 * 60))
        if minutes >= 24 * 60:
            minutes = 0
        return _minutes_to_hhmm(minutes)
    if val == int(val) and abs(val) < 1e15:
        return str(int(val))
    # Trim trailing zeros for other numbers.
    text = ("%f" % val).rstrip("0").rstrip(".")
    return text


def _workbook_sheets(
    zf: zipfile.ZipFile, names: dict[str, str]
) -> list[tuple[str, str]]:
    """Return [(sheet_name, worksheet_path), ...] in workbook order."""
    wb = _parse_xml(_read_zip_part(zf, names, "xl/workbook.xml"))
    rels_path = "xl/_rels/workbook.xml.rels"
    rels_root = _parse_xml(_read_zip_part(zf, names, rels_path))
    rid_to_target: dict[str, str] = {}
    for rel in rels_root.findall("Relationship"):
        rid = rel.attrib.get("Id") or rel.attrib.get("id")
        target = rel.attrib.get("Target") or ""
        typ = rel.attrib.get("Type") or ""
        if not rid or not target:
            continue
        if typ and "worksheet" not in typ.lower() and "Worksheet" not in typ:
            # Still accept if the target looks like a worksheet.
            if "worksheet" not in target.lower():
                continue
        target = target.replace("\\", "/")
        if target.startswith("/"):
            path = target.lstrip("/")
        elif target.startswith("xl/"):
            path = target
        else:
            path = "xl/" + target.lstrip("/")
        rid_to_target[rid] = path

    sheets_el = wb.find("sheets")
    result: list[tuple[str, str]] = []
    if sheets_el is None:
        return result
    for sh in sheets_el.findall("sheet"):
        name = sh.attrib.get("name") or ""
        rid = sh.attrib.get("id") or sh.attrib.get("r:id")
        if not rid or rid not in rid_to_target:
            continue
        result.append((name, rid_to_target[rid]))
    return result


def _read_worksheet(
    data: bytes,
    shared: list[str],
    xf_filled: list[bool],
    xf_time: list[bool],
) -> dict[tuple[int, int], dict[str, Any]]:
    root = _parse_xml(data)
    cells: dict[tuple[int, int], dict[str, Any]] = {}
    sheet_data = root.find("sheetData")
    if sheet_data is None:
        sheet_data = root

    for row_el in sheet_data.findall("row"):
        row_attr = row_el.attrib.get("r")
        try:
            row_idx_default = int(row_attr) - 1 if row_attr else None
        except ValueError:
            row_idx_default = None
        next_col = 0
        for c_el in row_el.findall("c"):
            ref = c_el.attrib.get("r")
            parsed = _col_row_from_ref(ref) if ref else None
            if parsed is not None:
                row, col = parsed
            else:
                if row_idx_default is None:
                    continue
                row, col = row_idx_default, next_col
            next_col = col + 1
            if row < 0 or col < 0 or row >= _MAX_ROWS or col >= _MAX_COLS:
                continue

            style_idx = 0
            if "s" in c_el.attrib:
                try:
                    style_idx = int(c_el.attrib["s"])
                except ValueError:
                    style_idx = 0
            filled = xf_filled[style_idx] if 0 <= style_idx < len(xf_filled) else False
            is_time = xf_time[style_idx] if 0 <= style_idx < len(xf_time) else False

            ctype = c_el.attrib.get("t", "")
            text = ""
            if ctype == "s":
                v_el = c_el.find("v")
                if v_el is not None and v_el.text is not None:
                    try:
                        idx = int(v_el.text)
                        if 0 <= idx < len(shared):
                            text = shared[idx]
                    except ValueError:
                        text = ""
            elif ctype == "inlineStr":
                is_el = c_el.find("is")
                if is_el is not None:
                    text = _local_texts(is_el)
            elif ctype == "b":
                v_el = c_el.find("v")
                raw = (v_el.text or "").strip() if v_el is not None else ""
                text = "TRUE" if raw in ("1", "true", "TRUE") else "FALSE"
            elif ctype == "str":
                v_el = c_el.find("v")
                text = v_el.text or "" if v_el is not None else ""
            elif ctype == "e":
                text = ""
            else:
                v_el = c_el.find("v")
                if v_el is not None and v_el.text is not None:
                    raw = v_el.text.strip()
                    if ctype in ("", "n") or ctype is None:
                        text = _number_to_text(raw, is_time)
                    else:
                        text = raw

            text = text if text is not None else ""
            if text != "" or filled:
                cells[(row, col)] = {"text": text, "filled": filled}
                if len(cells) > _MAX_CELLS:
                    _fail("Bảng lịch quá lớn.")

    # Merged ranges: every cell copies the top-left text and filled flag.
    merge_el = root.find("mergeCells")
    if merge_el is not None:
        budget = _MAX_MERGED_CELLS
        for mc in merge_el.findall("mergeCell"):
            rng = _parse_range(mc.attrib.get("ref") or "")
            if rng is None:
                continue
            r1, c1, r2, c2 = rng
            if r1 >= _MAX_ROWS or c1 >= _MAX_COLS:
                continue
            # A range as big as the whole sheet must not become a loop over a billion cells.
            r2, c2 = min(r2, _MAX_ROWS - 1), min(c2, _MAX_COLS - 1)
            budget -= (r2 - r1 + 1) * (c2 - c1 + 1)
            if budget < 0:
                _fail("Bảng lịch có quá nhiều ô gộp.")
            src = cells.get((r1, c1), {"text": "", "filled": False})
            src_text = src.get("text") or ""
            src_filled = bool(src.get("filled"))
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    if r >= _MAX_ROWS or c >= _MAX_COLS:
                        continue
                    if src_text != "" or src_filled:
                        cells[(r, c)] = {"text": src_text, "filled": src_filled}

    return cells


def read_xlsx(data: bytes) -> list[dict]:
    if not isinstance(data, (bytes, bytearray)):
        _fail()
    data = bytes(data)
    if len(data) < 4 or data[:2] != b"PK":
        _fail()
    bio = io.BytesIO(data)
    try:
        zf = zipfile.ZipFile(bio)
    except zipfile.BadZipFile:
        _fail()
    except Exception:
        _fail()

    try:
        _check_zip_safety(zf)
        names = _zip_namelist_map(zf)
        if "xl/workbook.xml" not in names:
            _fail()
        shared = _load_shared_strings(zf, names)
        xf_filled, xf_time = _load_styles(zf, names)
        sheet_list = _workbook_sheets(zf, names)
        if not sheet_list:
            _fail()
        out: list[dict] = []
        for name, path in sheet_list:
            part = _read_zip_part(zf, names, path)
            cells = _read_worksheet(part, shared, xf_filled, xf_time)
            out.append({"name": name, "cells": cells})
        return out
    except SheetError:
        raise
    except Exception:
        raise SheetError("File không đọc được.")
    finally:
        try:
            zf.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# CSV reading
# ---------------------------------------------------------------------------

def _decode_csv(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1258", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _sniff_delimiter(text: str) -> str:
    sample = text[:8192]
    counts = {
        ",": sample.count(","),
        ";": sample.count(";"),
        "\t": sample.count("\t"),
    }
    delim = max(counts, key=lambda d: counts[d])
    if counts[delim] == 0:
        return ","
    return delim


def read_csv(data: bytes) -> list[dict]:
    if not isinstance(data, (bytes, bytearray)):
        raise SheetError("File không đọc được.")
    data = bytes(data)
    if len(data) > _MAX_CSV_SIZE:
        raise SheetError("File quá lớn.")
    try:
        text = _decode_csv(data)
        delim = _sniff_delimiter(text)
        reader = csv.reader(io.StringIO(text), delimiter=delim)
        cells: dict[tuple[int, int], dict[str, Any]] = {}
        for r, row in enumerate(reader):
            if r >= _MAX_ROWS:
                break
            for c, value in enumerate(row):
                if c >= _MAX_COLS:
                    break
                text_v = value if value is not None else ""
                if text_v != "":
                    cells[(r, c)] = {"text": text_v, "filled": False}
        return [{"name": "CSV", "cells": cells}]
    except SheetError:
        raise
    except Exception:
        raise SheetError("File không đọc được.")


# ---------------------------------------------------------------------------
# Hour / court / date parsing
# ---------------------------------------------------------------------------

def _parse_clock_token(token: str, *, allow_plain: bool, as_end: bool) -> int | None:
    """Return minutes from midnight, or None."""
    t = _fold(token).replace(" ", "")
    t = t.replace(".", ":") if re.fullmatch(r"\d{1,2}\.\d{2}", t) else t
    if not t:
        return None
    # 24:00 / 24h only as an end.
    m24 = re.fullmatch(r"24(?::00|h00|h|g00|g)?", t)
    if m24:
        return 24 * 60 if as_end else None

    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= mi <= 59:
            return h * 60 + mi
        return None

    m = re.fullmatch(r"(\d{1,2})[hg](\d{2})?", t)
    if m:
        h = int(m.group(1))
        mi = int(m.group(2) or "0")
        if 0 <= h <= 23 and 0 <= mi <= 59:
            return h * 60 + mi
        return None

    if allow_plain and re.fullmatch(r"\d{1,2}", t):
        h = int(t)
        if 5 <= h <= 23:
            return h * 60
        if as_end and h == 24:
            return 24 * 60
        return None
    return None


def parse_hour_header(text: str) -> tuple[int, int | None] | None:
    """Parse an hour header into (start_min, end_min or None)."""
    if text is None:
        return None
    raw = str(text).strip()
    if not raw:
        return None
    s = raw.replace("–", "-").replace("—", "-").replace("−", "-")
    s = re.sub(r"\s+", "", s)
    # Range: 17h-18h, 17:00-18:00, 17-18
    if "-" in s:
        left, right = s.split("-", 1)
        if left and right:
            start = _parse_clock_token(left, allow_plain=True, as_end=False)
            end = _parse_clock_token(right, allow_plain=True, as_end=True)
            if start is not None and end is not None and end > start:
                return (start, end)
            return None
    start = _parse_clock_token(s, allow_plain=True, as_end=False)
    if start is None:
        return None
    return (start, None)


def parse_court_label(text: str, *, allow_bare: bool = True) -> str | None:
    """Normalise a court label to 'Sân 1' / 'Sân A', or None."""
    if text is None:
        return None
    folded = _fold(str(text))
    folded = re.sub(r"\s+", " ", folded).strip()
    if not folded:
        return None

    m = re.fullmatch(r"(?:san|court)\s*(?:so\s*)?(\d+|[a-z])", folded)
    if m:
        token = m.group(1)
        if token.isdigit():
            return f"Sân {int(token)}"
        return f"Sân {token.upper()}"

    m = re.fullmatch(r"s\.?\s*(\d+)", folded)
    if m:
        return f"Sân {int(m.group(1))}"

    if allow_bare:
        m = re.fullmatch(r"(\d{1,2})", folded)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 99:
                return f"Sân {n}"
        m = re.fullmatch(r"([a-z])", folded)
        if m:
            return f"Sân {m.group(1).upper()}"
    return None


def parse_date_in_text(text: str) -> tuple[str, tuple[int, int] | None]:
    """Return (iso_date or '', day_month or None)."""
    if not text:
        return "", None
    m = _DATE_RE.search(str(text))
    if not m:
        return "", None
    d, mo = int(m.group(1)), int(m.group(2))
    if not (1 <= d <= 31 and 1 <= mo <= 12):
        return "", None
    year_s = m.group(3)
    if year_s:
        year = int(year_s)
        if year < 100:
            year += 2000
        try:
            iso = datetime.date(year, mo, d).isoformat()
        except ValueError:
            return "", None
        return iso, (d, mo)
    return "", (d, mo)


def _find_block_date(
    sheet: dict,
    top_row: int,
    left_col: int,
    right_col: int,
) -> tuple[str, tuple[int, int] | None]:
    """Look at the corner and up to 3 lines above the header."""
    # Corner / header line label first, then rows above.
    rows_to_scan = [top_row] + [top_row - k for k in (1, 2, 3) if top_row - k >= 0]
    col_from = max(0, left_col - 1)
    col_to = min(_MAX_COLS - 1, right_col)
    for r in rows_to_scan:
        # Prefer the label/corner column, then the rest of the block.
        cols = [left_col] if r == top_row else []
        cols += [c for c in range(col_from, col_to + 1) if c not in cols]
        for c in cols:
            iso, dm = parse_date_in_text(_cell_text(sheet, r, c))
            if iso or dm:
                return iso, dm
    return "", None


def _infer_slots(
    headers: list[tuple[int, int | None]],
) -> list[tuple[int, int]] | None:
    if len(headers) < 3:
        return None
    starts = [h[0] for h in headers]
    for i in range(1, len(starts)):
        if starts[i] <= starts[i - 1]:
            return None
    steps = [starts[i] - starts[i - 1] for i in range(1, len(starts))]
    if any(step not in (30, 60) for step in steps):
        return None
    default_step = steps[-1] if steps else 60
    slots: list[tuple[int, int]] = []
    for i, (start, end) in enumerate(headers):
        if end is None:
            if i + 1 < len(headers):
                end = headers[i + 1][0]
            else:
                end = start + default_step
        if end <= start or end > 24 * 60:
            return None
        # Slot length should be 30 or 60 when inferred; explicit ranges may match.
        slots.append((start, end))
    return slots


def _is_free_cell(text: str, filled: bool, color_taken: bool) -> bool:
    folded = re.sub(r"\s+", " ", _fold(text)).strip()
    if folded not in FREE_WORDS:
        return False
    if color_taken and filled:
        return False
    return True


def _collect_hour_run(
    sheet: dict, row: int, col: int, *, horizontal: bool
) -> list[tuple[int, tuple[int, int | None]]]:
    """Collect consecutive hour headers starting at (row, col)."""
    run: list[tuple[int, tuple[int, int | None]]] = []
    r, c = row, col
    while 0 <= r < _MAX_ROWS and 0 <= c < _MAX_COLS:
        parsed = parse_hour_header(_cell_text(sheet, r, c))
        if parsed is None:
            break
        run.append((c if horizontal else r, parsed))
        if horizontal:
            c += 1
        else:
            r += 1
    return run


def _courts_rows_grid(
    sheet: dict,
    header_row: int,
    first_hour_col: int,
    hour_run: list[tuple[int, tuple[int, int | None]]],
    color_taken: bool,
) -> dict | None:
    label_col = first_hour_col - 1
    if label_col < 0:
        return None
    slots = _infer_slots([p for _, p in hour_run])
    if slots is None:
        return None
    hour_cols = [idx for idx, _ in hour_run]

    courts: list[str] = []
    court_rows: list[int] = []
    r = header_row + 1
    while r < _MAX_ROWS:
        label = parse_court_label(_cell_text(sheet, r, label_col), allow_bare=True)
        if label is None:
            break
        courts.append(label)
        court_rows.append(r)
        r += 1
    if not courts:
        return None

    taken: list[list[bool]] = []
    for cr in court_rows:
        row_taken: list[bool] = []
        for hc in hour_cols:
            text = _cell_text(sheet, cr, hc)
            filled = _cell_filled(sheet, cr, hc)
            # Missing cell -> free (unless we later consider fill; missing is empty).
            row_taken.append(not _is_free_cell(text, filled, color_taken))
        taken.append(row_taken)

    last_col = hour_cols[-1]
    iso, dm = _find_block_date(sheet, header_row, label_col, last_col)
    return {
        "date": iso,
        "day_month": dm,
        "courts": courts,
        "slots": slots,
        "taken": taken,
        "orientation": "courts_rows",
        "at": (header_row, label_col),
    }


def _hours_rows_grid(
    sheet: dict,
    first_hour_row: int,
    hour_col: int,
    hour_run: list[tuple[int, tuple[int, int | None]]],
    color_taken: bool,
) -> dict | None:
    court_header_row = first_hour_row - 1
    if court_header_row < 0:
        return None
    slots = _infer_slots([p for _, p in hour_run])
    if slots is None:
        return None
    hour_rows = [idx for idx, _ in hour_run]

    courts: list[str] = []
    court_cols: list[int] = []
    c = hour_col + 1
    while c < _MAX_COLS:
        label = parse_court_label(
            _cell_text(sheet, court_header_row, c), allow_bare=True
        )
        if label is None:
            break
        courts.append(label)
        court_cols.append(c)
        c += 1
    if not courts:
        return None

    taken: list[list[bool]] = []
    for cc in court_cols:
        col_taken: list[bool] = []
        for hr in hour_rows:
            text = _cell_text(sheet, hr, cc)
            filled = _cell_filled(sheet, hr, cc)
            col_taken.append(not _is_free_cell(text, filled, color_taken))
        taken.append(col_taken)

    last_col = court_cols[-1]
    iso, dm = _find_block_date(sheet, court_header_row, hour_col, last_col)
    return {
        "date": iso,
        "day_month": dm,
        "courts": courts,
        "slots": slots,
        "taken": taken,
        "orientation": "hours_rows",
        "at": (court_header_row, hour_col),
    }


def find_grids(sheet: dict, options: dict | None = None) -> list[dict]:
    options = options or {}
    orientation = options.get("orientation", "auto")
    color_taken = options.get("color_taken", True)
    if color_taken is None:
        color_taken = True

    max_r, max_c = _sheet_extent(sheet)
    if max_r < 0 or max_c < 0:
        return []

    grids: list[dict] = []
    used_blocks: set[tuple[str, int, int]] = set()

    want_cr = orientation in ("auto", "courts_rows")
    want_hr = orientation in ("auto", "hours_rows")

    # Only cells that exist can start a run of hours: the work follows the sheet's content, not
    # its size. A run starts at an hour cell whose left (or upper) neighbour is not an hour.
    keys = [k for k in sheet.get("cells", {}) if 0 <= k[0] < _MAX_ROWS and 0 <= k[1] < _MAX_COLS]
    hourish = {k for k in keys if parse_hour_header(_cell_text(sheet, k[0], k[1])) is not None}

    if want_cr:
        for r, c in sorted(hourish):
            if (r, c - 1) in hourish:
                continue
            run = _collect_hour_run(sheet, r, c, horizontal=True)
            if len(run) >= 3:
                grid = _courts_rows_grid(sheet, r, c, run, bool(color_taken))
                if grid is not None:
                    key = ("courts_rows", grid["at"][0], grid["at"][1])
                    if key not in used_blocks:
                        used_blocks.add(key)
                        grids.append(grid)

    if want_hr:
        for c, r in sorted((k[1], k[0]) for k in hourish):
            if (r - 1, c) in hourish:
                continue
            run = _collect_hour_run(sheet, r, c, horizontal=False)
            if len(run) >= 3:
                grid = _hours_rows_grid(sheet, r, c, run, bool(color_taken))
                if grid is not None:
                    key = ("hours_rows", grid["at"][0], grid["at"][1])
                    if key not in used_blocks:
                        used_blocks.add(key)
                        grids.append(grid)

    # Stable order: top-to-bottom, left-to-right.
    grids.sort(key=lambda g: (g["at"][0], g["at"][1], g["orientation"]))
    return grids


def _sheet_name_matches_day(sheet_name: str, day: datetime.date) -> bool:
    if not sheet_name:
        return False
    iso, dm = parse_date_in_text(sheet_name)
    if iso:
        return iso == day.isoformat()
    if dm:
        return dm == (day.day, day.month)
    # Also accept unpadded d/m appearing as substrings already handled by regex.
    return False


def grid_for_day(
    grids: list[dict], day: datetime.date, sheet_name: str = ""
) -> dict | None:
    if not grids:
        return None
    iso = day.isoformat()
    dm = (day.day, day.month)

    exact = [g for g in grids if g.get("date") == iso]
    if exact:
        return exact[0]

    by_dm = [g for g in grids if g.get("day_month") == dm]
    if by_dm:
        return by_dm[0]

    if _sheet_name_matches_day(sheet_name, day) and len(grids) == 1:
        return grids[0]

    undated = [
        g for g in grids if not g.get("date") and g.get("day_month") is None
    ]
    if len(undated) == 1:
        return undated[0]
    return None


def _slots_cover(slots: list[tuple[int, int]], start: int, end: int) -> bool:
    """True if the union of slots fully covers [start, end)."""
    pieces = sorted((s, e) for s, e in slots if s < end and e > start)
    if not pieces:
        return False
    covered_until = start
    for s, e in pieces:
        if s > covered_until:
            return False
        if e > covered_until:
            covered_until = e
        if covered_until >= end:
            return True
    return covered_until >= end


def free_hours(
    grid: dict, window: tuple[int, int] | None = None
) -> dict[str, list[int]]:
    slots: list[tuple[int, int]] = list(grid.get("slots") or [])
    courts: list[str] = list(grid.get("courts") or [])
    taken: list[list[bool]] = list(grid.get("taken") or [])
    result: dict[str, list[int]] = {}
    for i, court in enumerate(courts):
        hours: list[int] = []
        row_taken = taken[i] if i < len(taken) else []
        for H in range(24):
            if window is not None:
                lo, hi = window
                if not (lo <= H < hi):
                    continue
            start, end = H * 60, H * 60 + 60
            overlapping = [
                j
                for j, (s, e) in enumerate(slots)
                if s < end and e > start
            ]
            if not overlapping:
                continue
            overlap_slots = [slots[j] for j in overlapping]
            if not _slots_cover(overlap_slots, start, end):
                continue
            if all(
                (j >= len(row_taken)) or (not row_taken[j]) for j in overlapping
            ):
                hours.append(H)
        result[court] = hours
    return result


def _fmt_hm(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}"


def summary(grid: dict) -> dict:
    courts = grid.get("courts") or []
    slots = grid.get("slots") or []
    taken = grid.get("taken") or []
    n_free = 0
    n_taken = 0
    for i in range(len(courts)):
        row = taken[i] if i < len(taken) else []
        for j in range(len(slots)):
            is_taken = bool(row[j]) if j < len(row) else False
            if is_taken:
                n_taken += 1
            else:
                n_free += 1
    from_s = _fmt_hm(slots[0][0]) if slots else ""
    to_s = _fmt_hm(slots[-1][1]) if slots else ""
    return {
        "courts": len(courts),
        "from": from_s,
        "to": to_s,
        "free": n_free,
        "taken": n_taken,
    }
