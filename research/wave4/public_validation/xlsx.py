"""Read the literal cells of a named sheet from verified OOXML workbook bytes.

Worksheet coordinates and numeric cell lexemes survive extraction. Consumers
assign units and interpret date serials using the source-specific contract.
"""

from decimal import Decimal
from io import BytesIO
from pathlib import PurePosixPath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile


MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
DOC_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
COORDINATE = re.compile(r"([A-Z]+)([1-9][0-9]*)")


def _sheet_part(book: ZipFile, sheet_name: str) -> str:
    workbook = ET.fromstring(book.read("xl/workbook.xml"))
    sheets = workbook.findall(f"{MAIN}sheets/{MAIN}sheet")
    matches = [sheet for sheet in sheets if sheet.get("name") == sheet_name]
    if len(matches) != 1:
        raise ValueError(f"expected a unique worksheet named {sheet_name!r}")
    relationship_id = matches[0].attrib[f"{DOC_REL}id"]
    relations = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
    matches = [
        item for item in relations.findall(f"{PKG_REL}Relationship")
        if item.get("Id") == relationship_id
        and item.get("Type") == DOC_REL[1:-1] + "/worksheet"
        and item.get("TargetMode") != "External"
    ]
    if len(matches) != 1:
        raise ValueError(f"expected a unique worksheet part for {sheet_name!r}")
    target = PurePosixPath(matches[0].attrib["Target"])
    if ".." in target.parts:
        raise ValueError(f"worksheet part must be inside the XLSX archive: {target}")
    return str(target.relative_to("/") if target.is_absolute() else PurePosixPath("xl") / target)


def _string(element: ET.Element) -> str:
    spans = element.findall(f"{MAIN}t") + element.findall(f"{MAIN}r/{MAIN}t")
    return "".join(span.text or "" for span in spans)


def read_sheet(
    payload: bytes, sheet_name: str, *, allow_formulas: bool = False
) -> dict[int, dict[str, str | Decimal]]:
    """Read present literal values by sheet row and Excel column.

    Numeric cells, including dates, are Decimal values. Formulas are rejected
    unless the caller explicitly admits their deposited cached values.
    """
    with ZipFile(BytesIO(payload)) as book:
        sheet = ET.fromstring(book.read(_sheet_part(book, sheet_name)))
        shared_strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
            shared_strings = [_string(item) for item in strings.findall(f"{MAIN}si")]

    rows: dict[int, dict[str, str | Decimal]] = {}
    for row_node in sheet.findall(f"{MAIN}sheetData/{MAIN}row"):
        row = int(row_node.attrib["r"])
        if row < 1 or row in rows:
            raise ValueError(f"invalid or duplicate worksheet row {row}")
        cells: dict[str, str | Decimal] = {}
        seen = set()
        for cell in row_node.findall(f"{MAIN}c"):
            coordinate = cell.get("r", "")
            match = COORDINATE.fullmatch(coordinate)
            if not match or int(match.group(2)) != row or match.group(1) in seen:
                raise ValueError(f"invalid or duplicate cell coordinate {coordinate!r} in row {row}")
            column = match.group(1)
            seen.add(column)

            formula = cell.find(f"{MAIN}f")
            value = cell.findtext(f"{MAIN}v")
            if formula is not None and (not allow_formulas or not value):
                raise ValueError(f"formula without admitted cached value in {coordinate}")
            cell_type = cell.get("t", "n")
            if cell_type == "inlineStr":
                cells[column] = _string(cell.find(f"{MAIN}is"))
            elif value:
                if cell_type == "s":
                    index = int(value)
                    if not 0 <= index < len(shared_strings):
                        raise ValueError(f"invalid shared string index in {coordinate}")
                    cells[column] = shared_strings[index]
                elif cell_type == "str":
                    cells[column] = value
                elif cell_type == "n":
                    number = Decimal(value)
                    if not number.is_finite():
                        raise ValueError(f"nonfinite cell {coordinate}")
                    cells[column] = number
                else:
                    raise ValueError(f"unsupported cell type {cell_type!r} in {coordinate}")
        rows[row] = cells
    return rows
