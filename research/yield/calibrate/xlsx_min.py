"""Minimal stdlib XLSX sheet reader for the untrusted 4TU greenhouse deposit (cached literal values only).

Cells of type 'e' (Excel errors) become None; formulas are read through their cached value.  No code from the
workbook is executed and nothing outside the ZIP is touched.
"""
from __future__ import annotations

import re
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P = "{http://schemas.openxmlformats.org/package/2006/relationships}"
COORD = re.compile(r"([A-Z]+)([0-9]+)")


def _text(el):
    return "".join(t.text or "" for t in el.iter(f"{M}t"))


def sheet_names(payload: bytes) -> list[str]:
    with ZipFile(BytesIO(payload)) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.findall(f"{M}sheets/{M}sheet")]


def read_sheet(payload: bytes, name: str) -> dict[int, dict[str, object]]:
    with ZipFile(BytesIO(payload)) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid = [s.get(f"{R}id") for s in wb.findall(f"{M}sheets/{M}sheet") if s.get("name") == name]
        if len(rid) != 1:
            raise ValueError(f"no unique sheet {name!r}")
        tgt = [r.get("Target") for r in rels.findall(f"{P}Relationship") if r.get("Id") == rid[0]][0]
        tgt = tgt.lstrip("/")
        part = tgt if tgt.startswith("xl/") else "xl/" + tgt
        if ".." in part:
            raise ValueError("unsafe part path")
        sst = []
        if "xl/sharedStrings.xml" in z.namelist():
            sst = [_text(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{M}si")]
        sheet = ET.fromstring(z.read(part))
    rows: dict[int, dict[str, object]] = {}
    for rn in sheet.findall(f"{M}sheetData/{M}row"):
        cells: dict[str, object] = {}
        for c in rn.findall(f"{M}c"):
            m = COORD.fullmatch(c.get("r", ""))
            if not m:
                continue
            t = c.get("t", "n")
            v = c.findtext(f"{M}v")
            if t == "inlineStr":
                cells[m.group(1)] = _text(c.find(f"{M}is"))
            elif v is None or v == "":
                continue
            elif t == "s":
                cells[m.group(1)] = sst[int(v)]
            elif t == "str":
                cells[m.group(1)] = v
            elif t == "e":
                cells[m.group(1)] = None
            elif t == "b":
                cells[m.group(1)] = bool(int(v))
            else:
                try:
                    cells[m.group(1)] = float(v)
                except ValueError:
                    cells[m.group(1)] = v
        rows[int(rn.get("r"))] = cells
    return rows
