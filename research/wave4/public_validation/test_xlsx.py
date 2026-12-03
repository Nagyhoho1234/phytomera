from decimal import Decimal
from io import BytesIO
import unittest
from zipfile import ZipFile

from research.wave4.public_validation.xlsx import MAIN, DOC_REL, PKG_REL, read_sheet


def workbook(cells: str) -> bytes:
    payload = BytesIO()
    with ZipFile(payload, mode="w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{MAIN[1:-1]}" xmlns:r="{DOC_REL[1:-1]}">'
            '<sheets><sheet name="Measurements" r:id="rId3"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{PKG_REL[1:-1]}">'
            f'<Relationship Id="rId3" Type="{DOC_REL[1:-1]}/worksheet" '
            'Target="/xl/worksheets/sheet17.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="{MAIN[1:-1]}"><si><r><t>Sample</t></r><r><t> ID</t></r></si></sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet17.xml",
            f'<worksheet xmlns="{MAIN[1:-1]}"><sheetData><row r="7">'
            f'{cells}</row></sheetData></worksheet>',
        )
    return payload.getvalue()


class ReadSheetTests(unittest.TestCase):
    def test_numeric_lexemes_missing_cells_and_typed_strings(self):
        payload = workbook(
            '<c r="A7" t="s"><v>0</v></c><c r="B7"/>'
            '<c r="D7"><v>1.4206999999999999E-2</v></c>'
            '<c r="AA7" t="inlineStr"><is><t> raw </t></is></c>'
        )
        self.assertEqual(
            read_sheet(payload, "Measurements"),
            {7: {"A": "Sample ID", "D": Decimal("1.4206999999999999E-2"), "AA": " raw "}},
        )

    def test_worksheet_name_and_coordinates_are_checked(self):
        with self.assertRaisesRegex(ValueError, "unique worksheet"):
            read_sheet(workbook(""), "Sheet1")
        for cells in ['<c r="A8"/>', '<c r="A7"/><c r="A7"/>']:
            with self.subTest(cells=cells), self.assertRaisesRegex(ValueError, "coordinate"):
                read_sheet(workbook(cells), "Measurements")

    def test_formula_requires_explicit_cached_value_acceptance(self):
        payload = workbook('<c r="A7"><f>1+2</f><v>3</v></c>')
        with self.assertRaisesRegex(ValueError, "formula"):
            read_sheet(payload, "Measurements")
        self.assertEqual(read_sheet(payload, "Measurements", allow_formulas=True), {7: {"A": Decimal(3)}})
        with self.assertRaisesRegex(ValueError, "formula"):
            read_sheet(workbook('<c r="A7"><f>1+2</f></c>'), "Measurements", allow_formulas=True)

    def test_negative_shared_string_index_and_nonfinite_numeric_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "shared string index"):
            read_sheet(workbook('<c r="A7" t="s"><v>-1</v></c>'), "Measurements")
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            read_sheet(workbook('<c r="A7"><v>NaN</v></c>'), "Measurements")
