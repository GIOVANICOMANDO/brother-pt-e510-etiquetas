import tempfile
import unittest
from pathlib import Path

from label_data import LabelEntry, format_txt, parse_txt, validate_entries


class LabelDataTests(unittest.TestCase):
    def test_reads_multiple_rails_and_trailing_empty_fields(self) -> None:
        contents = (
            "TRILHO;1\n"
            "GRANDE;3;GERAL;\n"
            "ESPACO;4;;\n"
            "DESC;3;CONDENSADORA VRF;CIRC. AC1\n"
            "TRILHO;2\n"
            "DESC;1;BOMBA;\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "labels.txt"
            path.write_text(contents, encoding="utf-8")
            entries = parse_txt(path)
        self.assertEqual(
            entries,
            [
                LabelEntry(1, "GRANDE", 3, "GERAL", ""),
                LabelEntry(1, "ESPACO", 4, "", ""),
                LabelEntry(1, "DESC", 3, "CONDENSADORA VRF", "CIRC. AC1"),
                LabelEntry(2, "DESC", 1, "BOMBA", ""),
            ],
        )
        self.assertEqual(validate_entries(entries), [])

    def test_reports_malformed_rows_with_line_number(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "labels.txt"
            path.write_text("TRILHO;1\nGRANDE;3;GERAL;;\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Linha 2"):
                parse_txt(path)

    def test_format_txt_keeps_four_fields(self) -> None:
        entries = [LabelEntry(1, "GRANDE", 3, "GERAL", "")]
        self.assertEqual(format_txt(entries), "TRILHO;1\nGRANDE;3;GERAL;")

    def test_rejects_delimiter_inside_text(self) -> None:
        entries = [LabelEntry(1, "DESC", 1, "BOMBA; RESERVA", "")]
        self.assertIn("ponto e vírgula", validate_entries(entries)[0])


if __name__ == "__main__":
    unittest.main()
