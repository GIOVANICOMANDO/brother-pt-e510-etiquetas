import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from label_data import LabelEntry
from lbx_writer import generate_lbx


def local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


SAMPLE = os.environ.get(
    "BROTHER_SAMPLE_LBX", str(Path(__file__).resolve().parents[1] / "modelo_exemplo.lbx")
)


@unittest.skipUnless(SAMPLE and Path(SAMPLE).is_file(), "defina BROTHER_SAMPLE_LBX para testar")
class LbxWriterTests(unittest.TestCase):
    def test_generates_root_xml_and_unique_text_objects(self) -> None:
        entries = [
            LabelEntry(1, "GRANDE", 3, "GERAL", ""),
            LabelEntry(1, "ESPACO", 4, "", ""),
            LabelEntry(1, "DESC", 2, "CONDENSADORA VRF", "CIRC. AC1"),
        ]
        result, warnings = generate_lbx(SAMPLE, entries, 1)
        self.assertIsInstance(result, bytes)
        self.assertTrue(any("DESC" in warning for warning in warnings) or not warnings)

        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            self.assertEqual(set(archive.namelist()), {"label.xml", "prop.xml"})
            label_bytes = archive.read("label.xml")
            prop_bytes = archive.read("prop.xml")

        root = ET.fromstring(label_bytes)
        ET.fromstring(prop_bytes)
        table = next(element for element in root.iter() if local(element) == "table")
        style = next(element for element in table.iter() if local(element) == "tableStyle")
        self.assertEqual(style.get("column"), "3")
        cells = [element for element in table.iter() if local(element) == "cell"]
        self.assertEqual(len(cells), 6)

        for row in (1, 2):
            blank = next(
                cell for cell in cells
                if cell.get("addressX") == "2" and cell.get("addressY") == str(row)
            )
            data = next(
                child
                for text in blank.iter()
                if local(text) == "text"
                for child in text.iter()
                if local(child) == "data"
            )
            self.assertEqual(data.text, None)
            self.assertFalse(
                any(local(child) == "stringItem" for child in blank.iter())
            )

        names = []
        object_ids = []
        for element in root.iter():
            if local(element) == "expanded":
                if element.get("objectName"):
                    names.append(element.get("objectName"))
                if element.get("objectID"):
                    object_ids.append(element.get("objectID"))
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(object_ids), len(set(object_ids)))

    def test_creates_one_xml_zip_per_requested_rail(self) -> None:
        entries = [LabelEntry(2, "DESC", 1, "MOTOR", "CIRC. M1")]
        result, _ = generate_lbx(SAMPLE, entries, 2)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "track.lbx"
            path.write_bytes(result)
            with zipfile.ZipFile(path) as archive:
                root = ET.fromstring(archive.read("label.xml"))
        grid = next(element for element in root.iter() if local(element) == "gridPosition")
        self.assertEqual(len(grid.get("x", "").split()), 2)

    def test_updates_cell_text_geometry_and_font_sizes(self) -> None:
        entries = [LabelEntry(1, "GRANDE", 3, "MOTOR / BOMBAS", "CIRC. M1")]
        result, _ = generate_lbx(SAMPLE, entries, 1)
        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            root = ET.fromstring(archive.read("label.xml"))

        data = [element for element in root.iter() if local(element) == "data"]
        upper = next(element for element in data if element.text == "MOTOR\nBOMBAS")
        upper_item = next(
            element for element in root.iter()
            if local(element) == "stringItem" and element.get("charLen") == "12"
        )
        self.assertIsNotNone(upper)
        self.assertEqual(upper_item.get("charLen"), "12")

        font_sizes = {
            element.get("size")
            for element in root.iter()
            if local(element) == "fontExt"
        }
        self.assertIn("8pt", font_sizes)
        self.assertIn("4.5pt", font_sizes)

        paper = next(element for element in root.iter() if local(element) == "paper")
        self.assertEqual(paper.get("autoLength"), "true")
        self.assertEqual(paper.get("width"), "51.0228pt")

    def test_refuses_to_discard_text_from_space_cells(self) -> None:
        entries = [LabelEntry(1, "ESPACO", 1, "TEXTO NÃO PERMITIDO", "")]
        with self.assertRaisesRegex(ValueError, "ESPACO"):
            generate_lbx(SAMPLE, entries, 1)


if __name__ == "__main__":
    unittest.main()
