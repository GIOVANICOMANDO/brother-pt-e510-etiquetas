import tempfile
import unittest
from pathlib import Path

try:
    import pymupdf
except ImportError:
    pymupdf = None

from pdf_reader import extract_pdf_text


@unittest.skipIf(pymupdf is None, "instale requirements.txt para testar PDF")
class PdfReaderTests(unittest.TestCase):
    def test_extracts_text_and_marks_detected_terms_for_review(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "diagram.pdf"
            document = pymupdf.open()
            page = document.new_page()
            page.insert_text((72, 72), "CIRC. AC1 230V 4kW TRILHO 1")
            document.save(path)
            document.close()

            text, warnings = extract_pdf_text(path)

        self.assertIn("CIRC. AC1", text)
        self.assertTrue(any("Circuitos encontrados" in warning for warning in warnings))
        self.assertTrue(any("Potências encontrados" in warning for warning in warnings))
        self.assertTrue(any("Trilhos encontrados" in warning for warning in warnings))


if __name__ == "__main__":
    unittest.main()
