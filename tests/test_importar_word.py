import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document

from scripts import importar_word


class ImportarWordTests(unittest.TestCase):
    def make_docx(self, path: Path, start: int, end: int) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        document = Document()
        document.add_paragraph("CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988.")
        for number in range(start, end + 1):
            document.add_paragraph(
                f"Art. {number}º Este dispositivo estabelece uma regra constitucional "
                f"de teste para o artigo número {number}."
            )
            document.add_paragraph("§ 1º A regra será aplicada nos termos deste artigo.")
            document.add_paragraph("I - observar o texto constitucional.")
        document.save(path)

    def test_imports_two_constitution_ranges_from_distinct_folders_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_docx(root / "Constitucional" / "art_5ao17.docx", 5, 17)
            self.make_docx(root / "Administrativo" / "Art_37ao41.docx", 37, 41)
            with patch.object(importar_word.monitor, "fetch_text_with_diagnostics") as external:
                result = importar_word.import_documents(root, "owner/repo", "abc123")
            external.assert_not_called()
            self.assertEqual({law["id"] for law in result["laws"]},
                             {"constituicao-art-5-17", "constituicao-art-37-41"})
            self.assertEqual(result["snapshots"]["constituicao-art-5-17"]["article_count"], 13)
            self.assertEqual(result["snapshots"]["constituicao-art-37-41"]["article_count"], 5)
            self.assertEqual(result["manifest"]["status"], "biblioteca_word")

    def test_empty_folders_produce_empty_library_and_no_remote_lookup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in importar_word.FOLDERS:
                (root / folder).mkdir()
            with patch.object(importar_word.monitor, "fetch_text_with_diagnostics") as external:
                result = importar_word.import_documents(root, "owner/repo", "abc123")
            external.assert_not_called()
            self.assertEqual(result["laws"], [])
            self.assertEqual(result["manifest"]["status"], "aguardando_word")

    def test_missing_required_article_aborts_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_docx(root / "Constitucional" / "art_5ao17.docx", 5, 16)
            with self.assertRaises(ValueError):
                importar_word.import_documents(root, "owner/repo", "abc123")


if __name__ == "__main__":
    unittest.main()
