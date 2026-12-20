"""Unit tests for court_sheet. Builds minimal xlsx files in-memory."""

from __future__ import annotations

import datetime
import io
import unittest
import zipfile
from xml.sax.saxutils import escape

import court_sheet as cs


NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def col_letter(col: int) -> str:
    n = col + 1
    letters = []
    while n:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def cell_ref(row: int, col: int) -> str:
    return f"{col_letter(col)}{row + 1}"


def build_xlsx(
    sheets: list[dict],
    *,
    extra_parts: dict[str, bytes] | None = None,
    doctype_in: str | None = None,
) -> bytes:
    """Build a minimal .xlsx.

    Each sheet dict:
      name: str
      cells: {(row, col): str | number | dict}
        dict keys: text, value, type ('s','inlineStr','n','b'), fill ('red','white',None),
                   time (bool), merge (e.g. 'B2:C2' only on top-left)
    """
    shared: list[str] = []
    shared_index: dict[str, int] = {}

    def sst_id(text: str) -> int:
        if text not in shared_index:
            shared_index[text] = len(shared)
            shared.append(text)
        return shared_index[text]

    # fills: 0 none, 1 gray125, 2 red solid, 3 white solid
    # xfs: 0 default, 1 red fill, 2 white fill, 3 time format
    styles_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="{NS_MAIN}">
  <numFmts count="1">
    <numFmt numFmtId="164" formatCode="hh:mm"/>
  </numFmts>
  <fills count="4">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFF0000"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFFFFF"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <cellXfs count="4">
    <xf numFmtId="0" fillId="0" fontId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fillId="2" fontId="0" borderId="0" xfId="0" applyFill="1"/>
    <xf numFmtId="0" fillId="3" fontId="0" borderId="0" xfId="0" applyFill="1"/>
    <xf numFmtId="164" fillId="0" fontId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
  </cellXfs>
</styleSheet>
"""

    sheet_xmls: list[str] = []
    for sheet in sheets:
        cells = sheet.get("cells") or {}
        merges: list[str] = []
        rows_map: dict[int, list[tuple[int, str]]] = {}
        for (r, c), raw in cells.items():
            spec: dict
            if isinstance(raw, dict):
                spec = raw
            else:
                spec = {"value": raw}
            fill = spec.get("fill")
            style = 0
            if fill == "red":
                style = 1
            elif fill == "white":
                style = 2
            elif spec.get("time"):
                style = 3
            ref = cell_ref(r, c)
            ctype = spec.get("type")
            value = spec.get("value", spec.get("text", ""))
            inner = ""
            attrs = f' r="{ref}"'
            if style:
                attrs += f' s="{style}"'
            if ctype == "inlineStr" or spec.get("inline"):
                attrs += ' t="inlineStr"'
                inner = f"<is><t>{escape(str(value))}</t></is>"
            elif ctype == "b":
                attrs += ' t="b"'
                inner = f"<v>{1 if value else 0}</v>"
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                inner = f"<v>{value}</v>"
            elif ctype == "n":
                inner = f"<v>{value}</v>"
            else:
                text = "" if value is None else str(value)
                if text != "" or fill:
                    if text != "":
                        attrs += ' t="s"'
                        inner = f"<v>{sst_id(text)}</v>"
            xml_c = f"<c{attrs}>{inner}</c>"
            rows_map.setdefault(r, []).append((c, xml_c))
            if spec.get("merge"):
                merges.append(spec["merge"])

        row_xml = []
        for r in sorted(rows_map):
            cols = sorted(rows_map[r], key=lambda x: x[0])
            row_xml.append(
                f'<row r="{r + 1}">' + "".join(x[1] for x in cols) + "</row>"
            )
        merge_xml = ""
        if merges:
            parts = "".join(f'<mergeCell ref="{m}"/>' for m in merges)
            merge_xml = f'<mergeCells count="{len(merges)}">{parts}</mergeCells>'
        sheet_xmls.append(
            f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="{NS_MAIN}">
  <sheetData>
    {''.join(row_xml)}
  </sheetData>
  {merge_xml}
</worksheet>
"""
        )

    sst_items = []
    for s in shared:
        sst_items.append(f"<si><t>{escape(s)}</t></si>")
    sst_xml = (
        f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<sst xmlns="{NS_MAIN}" count="{len(shared)}" uniqueCount="{len(shared)}">
{''.join(sst_items)}
</sst>
"""
    )

    sheet_nodes = []
    rel_nodes = [
        f'<Relationship Id="rIdStyles" Type="{NS_REL}/styles" Target="styles.xml"/>',
        f'<Relationship Id="rIdShared" Type="{NS_REL}/sharedStrings" Target="sharedStrings.xml"/>',
    ]
    overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
    ]
    for i, sheet in enumerate(sheets, start=1):
        sheet_nodes.append(
            f'<sheet name="{escape(sheet.get("name") or f"Sheet{i}")}" sheetId="{i}" r:id="rId{i}"/>'
        )
        rel_nodes.append(
            f'<Relationship Id="rId{i}" Type="{NS_REL}/worksheet" Target="worksheets/sheet{i}.xml"/>'
        )
        overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )

    workbook_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">
  <sheets>
    {''.join(sheet_nodes)}
  </sheets>
</workbook>
"""
    rels_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{NS_PKG}">
  {''.join(rel_nodes)}
</Relationships>
"""
    root_rels = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{NS_PKG}">
  <Relationship Id="rId1" Type="{NS_REL}/officeDocument" Target="xl/workbook.xml"/>
</Relationships>
"""
    content_types = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="{NS_CT}">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  {''.join(overrides)}
</Types>
"""

    def maybe_doctype(name: str, payload: str) -> bytes:
        data = payload.encode("utf-8")
        if doctype_in and name == doctype_in:
            data = b'<!DOCTYPE foo [<!ENTITY x "y">]>\n' + data
        return data

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", maybe_doctype("[Content_Types].xml", content_types))
        zf.writestr("_rels/.rels", maybe_doctype("_rels/.rels", root_rels))
        zf.writestr("xl/workbook.xml", maybe_doctype("xl/workbook.xml", workbook_xml))
        zf.writestr("xl/_rels/workbook.xml.rels", maybe_doctype("xl/_rels/workbook.xml.rels", rels_xml))
        zf.writestr("xl/styles.xml", maybe_doctype("xl/styles.xml", styles_xml))
        zf.writestr("xl/sharedStrings.xml", maybe_doctype("xl/sharedStrings.xml", sst_xml))
        for i, xml in enumerate(sheet_xmls, start=1):
            path = f"xl/worksheets/sheet{i}.xml"
            zf.writestr(path, maybe_doctype(path, xml))
        if extra_parts:
            for name, payload in extra_parts.items():
                zf.writestr(name, payload)
    return buf.getvalue()


def courts_rows_sheet(bookings=None, hours=None, extra=None, name="Lịch"):
    """Simple courts_rows layout.

    Row 0: corner + hours
    Rows 1+: court label + cells
    bookings: {(court_index, hour_index): value or dict}
    """
    hours = hours or ["17h", "18h", "19h", "20h", "21h"]
    courts = ["Sân 1", "Sân 2", "Sân 3"]
    cells = {(0, 0): "Ca"}
    for i, h in enumerate(hours):
        cells[(0, i + 1)] = h
    for ci, court in enumerate(courts):
        cells[(ci + 1, 0)] = court
    bookings = bookings or {}
    for (ci, hi), val in bookings.items():
        cells[(ci + 1, hi + 1)] = val
    if extra:
        cells.update(extra)
    return {"name": name, "cells": cells}


class TestSheetLink(unittest.TestCase):
    def test_good_links(self):
        sid = "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms"
        self.assertEqual(
            cs.sheet_link(f"https://docs.google.com/spreadsheets/d/{sid}/edit"),
            (sid, "0"),
        )
        self.assertEqual(
            cs.sheet_link(
                f"https://docs.google.com/spreadsheets/d/{sid}/edit?usp=sharing"
            ),
            (sid, "0"),
        )
        self.assertEqual(
            cs.sheet_link(
                f"https://docs.google.com/spreadsheets/d/{sid}/edit#gid=123"
            ),
            (sid, "123"),
        )
        self.assertEqual(
            cs.sheet_link(
                f"https://docs.google.com/spreadsheets/d/{sid}/edit?gid=456"
            ),
            (sid, "456"),
        )
        self.assertEqual(
            cs.sheet_link(
                f"https://docs.google.com/spreadsheets/d/{sid}/edit?usp=sharing&gid=789"
            ),
            (sid, "789"),
        )

    def test_rejected_links(self):
        sid = "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms"
        self.assertIsNone(
            cs.sheet_link(
                "https://docs.google.com/spreadsheets/d/e/2PACX-1vQxxxxxxxxxxxxxxxxxxxx/pubhtml"
            )
        )
        self.assertIsNone(
            cs.sheet_link(f"https://example.com/spreadsheets/d/{sid}/edit")
        )
        self.assertIsNone(
            cs.sheet_link(f"http://docs.google.com/spreadsheets/d/{sid}/edit")
        )
        self.assertIsNone(
            cs.sheet_link(
                f"https://docs.google.com/spreadsheets/u/0/d/{sid}/edit"
            )
        )

    def test_export_url(self):
        self.assertEqual(
            cs.export_url("abc", "7"),
            "https://docs.google.com/spreadsheets/d/abc/export?format=xlsx&gid=7",
        )


class TestFindGrids(unittest.TestCase):
    def test_courts_rows_names_taken_empty_free(self):
        sheet_def = courts_rows_sheet(
            bookings={(0, 1): "Nguyen Van A", (1, 0): "0901234567"}
        )
        data = build_xlsx([sheet_def])
        sheets = cs.read_xlsx(data)
        grids = cs.find_grids(sheets[0])
        self.assertEqual(len(grids), 1)
        g = grids[0]
        self.assertEqual(g["orientation"], "courts_rows")
        self.assertEqual(g["courts"], ["Sân 1", "Sân 2", "Sân 3"])
        self.assertEqual(g["slots"][0], (17 * 60, 18 * 60))
        self.assertEqual(len(g["slots"]), 5)
        # Sân 1 hour 18h (index 1) taken; Sân 2 hour 17h taken; rest free
        self.assertTrue(g["taken"][0][1])
        self.assertTrue(g["taken"][1][0])
        self.assertFalse(g["taken"][0][0])
        self.assertFalse(g["taken"][2][4])
        blob = repr(g)
        self.assertNotIn("Nguyen Van A", blob)
        self.assertNotIn("0901234567", blob)

    def test_merged_cell_spans_two_hours(self):
        sheet_def = courts_rows_sheet(
            bookings={
                (0, 1): {"value": "Tran Thi B", "merge": "C2:D2"},
            }
        )
        data = build_xlsx([sheet_def])
        g = cs.find_grids(cs.read_xlsx(data)[0])[0]
        # hours 18h and 19h are columns C and D (hour index 1 and 2)
        self.assertTrue(g["taken"][0][1])
        self.assertTrue(g["taken"][0][2])
        self.assertFalse(g["taken"][0][0])
        self.assertNotIn("Tran Thi B", repr(g))

    def test_coloured_cell_and_white_fill(self):
        sheet_def = courts_rows_sheet(
            bookings={
                (0, 0): {"value": "", "fill": "red"},
                (0, 1): {"value": "", "fill": "white"},
            }
        )
        data = build_xlsx([sheet_def])
        sheet = cs.read_xlsx(data)[0]
        g = cs.find_grids(sheet)[0]
        self.assertTrue(g["taken"][0][0])  # red fill, no text
        self.assertFalse(g["taken"][0][1])  # white fill
        g2 = cs.find_grids(sheet, {"color_taken": False})[0]
        self.assertFalse(g2["taken"][0][0])

    def test_hours_rows_transposed(self):
        hours = ["17h", "18h", "19h", "20h"]
        courts = ["Sân 1", "Sân 2", "Sân 3"]
        cells = {(0, 0): "Ca"}
        for i, court in enumerate(courts):
            cells[(0, i + 1)] = court
        for i, h in enumerate(hours):
            cells[(i + 1, 0)] = h
        cells[(2, 1)] = "Le Van C"  # Sân 1 at 18h
        data = build_xlsx([{"name": "T", "cells": cells}])
        grids = cs.find_grids(cs.read_xlsx(data)[0], {"orientation": "hours_rows"})
        self.assertEqual(len(grids), 1)
        g = grids[0]
        self.assertEqual(g["orientation"], "hours_rows")
        self.assertEqual(g["courts"], ["Sân 1", "Sân 2", "Sân 3"])
        self.assertTrue(g["taken"][0][1])
        self.assertFalse(g["taken"][0][0])
        self.assertNotIn("Le Van C", repr(g))

    def test_two_day_blocks(self):
        hours = ["17h", "18h", "19h"]
        cells = {}
        # Block 1 at row 0, date above
        cells[(0, 0)] = "Thứ 4 23/12"
        cells[(1, 0)] = "Ca"
        for i, h in enumerate(hours):
            cells[(1, i + 1)] = h
        cells[(2, 0)] = "Sân 1"
        cells[(2, 1)] = "Khach 23"
        cells[(3, 0)] = "Sân 2"
        # Block 2
        cells[(5, 0)] = "Thứ 5 24/12"
        cells[(6, 0)] = "Ca"
        for i, h in enumerate(hours):
            cells[(6, i + 1)] = h
        cells[(7, 0)] = "Sân 1"
        cells[(8, 0)] = "Sân 2"
        cells[(7, 2)] = "Khach 24"
        data = build_xlsx([{"name": "Tuan", "cells": cells}])
        grids = cs.find_grids(cs.read_xlsx(data)[0])
        self.assertEqual(len(grids), 2)
        d23 = datetime.date(2026, 12, 23)
        d24 = datetime.date(2026, 12, 24)
        g23 = cs.grid_for_day(grids, d23, "Tuan")
        g24 = cs.grid_for_day(grids, d24, "Tuan")
        self.assertIsNotNone(g23)
        self.assertIsNotNone(g24)
        self.assertEqual(g23["day_month"], (23, 12))
        self.assertEqual(g24["day_month"], (24, 12))
        self.assertTrue(g23["taken"][0][0])
        self.assertTrue(g24["taken"][0][1])
        self.assertNotIn("Khach 23", repr(grids))
        self.assertNotIn("Khach 24", repr(grids))

    def test_half_hour_columns_free_hours(self):
        hours = ["17:00", "17:30", "18:00", "18:30", "19:00"]
        sheet_def = courts_rows_sheet(
            hours=hours,
            bookings={(0, 1): "Busy"},  # 17:30 taken -> hour 17 not free
        )
        data = build_xlsx([sheet_def])
        g = cs.find_grids(cs.read_xlsx(data)[0])[0]
        self.assertEqual(g["slots"][0], (17 * 60, 17 * 60 + 30))
        free = cs.free_hours(g)
        self.assertNotIn(17, free["Sân 1"])
        self.assertIn(18, free["Sân 1"])
        self.assertIn(17, free["Sân 2"])

    def test_time_cells_as_numbers(self):
        # 17:00 = 17/24 = 0.7083333...
        hours = [0.7083333, 0.75, 0.7916667, 0.8333333]
        cells = {(0, 0): "Ca"}
        for i, h in enumerate(hours):
            cells[(0, i + 1)] = {"value": h, "time": True}
        cells[(1, 0)] = "Sân 1"
        cells[(2, 0)] = "Sân 2"
        cells[(1, 2)] = "Pham D"
        data = build_xlsx([{"name": "Time", "cells": cells}])
        sheet = cs.read_xlsx(data)[0]
        # Header converted to HH:MM
        self.assertEqual(sheet["cells"][(0, 1)]["text"], "17:00")
        g = cs.find_grids(sheet)[0]
        self.assertEqual(g["slots"][0][0], 17 * 60)
        self.assertTrue(g["taken"][0][1])
        self.assertNotIn("Pham D", repr(g))

    def test_csv_semicolon(self):
        lines = [
            "Ca;17h;18h;19h;20h",
            "Sân 1;;Hoang E;;",
            "Sân 2;;;;",
            "Sân 3;;;;Mai F",
        ]
        data = "\n".join(lines).encode("utf-8")
        sheets = cs.read_csv(data)
        self.assertEqual(sheets[0]["name"], "CSV")
        g = cs.find_grids(sheets[0])[0]
        self.assertTrue(g["taken"][0][1])
        self.assertTrue(g["taken"][2][3])
        self.assertFalse(g["taken"][1][0])
        self.assertNotIn("Hoang E", repr(g))
        self.assertNotIn("Mai F", repr(g))

    def test_privacy_name_not_in_result(self):
        secret = "SECRET_CUSTOMER_XYZ"
        sheet_def = courts_rows_sheet(bookings={(2, 2): secret})
        g = cs.find_grids(cs.read_xlsx(build_xlsx([sheet_def]))[0])[0]
        self.assertNotIn(secret, repr(g))
        self.assertNotIn(secret, repr(cs.free_hours(g)))
        self.assertNotIn(secret, repr(cs.summary(g)))

    def test_free_hours_window(self):
        sheet_def = courts_rows_sheet(bookings={(0, 0): "X"})  # 17h taken
        g = cs.find_grids(cs.read_xlsx(build_xlsx([sheet_def]))[0])[0]
        free = cs.free_hours(g, window=(18, 21))
        self.assertEqual(free["Sân 1"], [18, 19, 20])
        self.assertNotIn(17, free["Sân 1"])
        self.assertNotIn(21, free["Sân 1"])
        free_all = cs.free_hours(g)
        self.assertNotIn(17, free_all["Sân 1"])
        self.assertIn(18, free_all["Sân 1"])

    def test_summary(self):
        sheet_def = courts_rows_sheet(bookings={(0, 0): "A"})
        g = cs.find_grids(cs.read_xlsx(build_xlsx([sheet_def]))[0])[0]
        s = cs.summary(g)
        self.assertEqual(s["courts"], 3)
        self.assertEqual(s["from"], "17:00")
        self.assertEqual(s["to"], "22:00")
        self.assertEqual(s["taken"], 1)
        self.assertEqual(s["free"], 3 * 5 - 1)


class TestSafety(unittest.TestCase):
    def test_not_a_zip(self):
        with self.assertRaises(cs.SheetError):
            cs.read_xlsx(b"this is not a zip file")

    def test_doctype_rejected(self):
        data = build_xlsx(
            [courts_rows_sheet()],
            doctype_in="xl/workbook.xml",
        )
        with self.assertRaises(cs.SheetError):
            cs.read_xlsx(data)

    def test_zip_bomb_huge_declared_size(self):
        # Highly compressible part larger than 1 MB -> ratio > 200.
        payload = b"\x00" * (2 * 1024 * 1024)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("xl/workbook.xml", b"<workbook/>")
            zf.writestr("bomb.bin", payload)
        with self.assertRaises(cs.SheetError):
            cs.read_xlsx(buf.getvalue())

    def test_csv_too_large(self):
        with self.assertRaises(cs.SheetError):
            cs.read_csv(b"a" * (2 * 1024 * 1024 + 10))


class TestReadHelpers(unittest.TestCase):
    def test_inline_and_rich_shared_strings(self):
        # inline string hour header
        cells = {
            (0, 0): "Ca",
            (0, 1): {"value": "17h", "inline": True},
            (0, 2): {"value": "18h", "inline": True},
            (0, 3): {"value": "19h", "inline": True},
            (1, 0): "Sân 1",
        }
        g = cs.find_grids(cs.read_xlsx(build_xlsx([{"name": "I", "cells": cells}]))[0])[0]
        self.assertEqual(len(g["slots"]), 3)

    def test_court_label_variants(self):
        self.assertEqual(cs.parse_court_label("SÂN 01"), "Sân 1")
        self.assertEqual(cs.parse_court_label("san so 2"), "Sân 2")
        self.assertEqual(cs.parse_court_label("S1"), "Sân 1")
        self.assertEqual(cs.parse_court_label("S.3"), "Sân 3")
        self.assertEqual(cs.parse_court_label("Court 4"), "Sân 4")
        self.assertEqual(cs.parse_court_label("Sân A"), "Sân A")

    def test_hour_range_header(self):
        self.assertEqual(cs.parse_hour_header("17h-18h30"), (17 * 60, 18 * 60 + 30))
        self.assertEqual(cs.parse_hour_header("17:00 - 18:00"), (17 * 60, 18 * 60))


if __name__ == "__main__":
    unittest.main()


class TestReviewSafety(unittest.TestCase):
    """Added on review (20/12/2026): a merge as big as the sheet, a UTF-16 part."""

    def test_huge_merge_is_clamped_not_looped(self):
        sheet = courts_rows_sheet(bookings={(0, 0): {"text": "Anh Minh", "merge": "B2:XFD1048576"}})
        data = build_xlsx([sheet])
        with self.assertRaises(cs.SheetError):
            cs.read_xlsx(data)  # 1 048 575 × 16 384 cells would be far over the budget

    def test_utf16_part_rejected(self):
        data = build_xlsx([courts_rows_sheet()])
        src = zipfile.ZipFile(io.BytesIO(data))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name in src.namelist():
                part = src.read(name)
                if name == "xl/workbook.xml":
                    part = part.decode("utf-8").replace('encoding="UTF-8"', 'encoding="UTF-16"').encode("utf-16")
                zf.writestr(name, part)
        with self.assertRaises(cs.SheetError):
            cs.read_xlsx(out.getvalue())
