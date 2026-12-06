import json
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

    def test_imports_both_constitution_ranges_from_constitucional_folder_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_docx(root / "Constitucional" / "art_5ao17.docx", 5, 17)
            self.make_docx(root / "Constitucional" / "Art_37ao41.docx", 37, 41)
            with patch.object(importar_word.monitor, "fetch_text_with_diagnostics") as external:
                result = importar_word.import_documents(root, "owner/repo", "abc123")
            external.assert_not_called()
            self.assertEqual({law["id"] for law in result["laws"]},
                             {"constituicao-art-5-17", "constituicao-art-37-41"})
            self.assertEqual(result["snapshots"]["constituicao-art-5-17"]["article_count"], 13)
            self.assertEqual(result["snapshots"]["constituicao-art-37-41"]["article_count"], 5)
            self.assertEqual(result["manifest"]["status"], "biblioteca_word")
            self.assertEqual({law["matter"] for law in result["laws"]}, {"Direito Constitucional"})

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

    def test_rebases_existing_question_literal_text_to_uploaded_word(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_docx(root / "Constitucional" / "art_5ao17.docx", 5, 17)
            base = root / "data" / "bancos-base"
            base.mkdir(parents=True)
            (base / "questoes.json").write_text(
                json.dumps({
                    "questions": [{
                        "id": "test-art5",
                        "law_id": "constituicao-1988",
                        "law_title": "Constituição Federal",
                        "category": "Direito Constitucional",
                        "article": "Art. 5º",
                        "article_key": "Art. 5",
                        "topic": "Direitos fundamentais",
                        "difficulty": "facil",
                        "legal_reference": "Art. 5º da Constituição Federal",
                        "explanation": "Certo. Fundamento legal: Art. 5º da Constituição Federal.",
                        "statement": "O artigo assegura direitos fundamentais.",
                        "answer": True,
                        "supporting_excerpts": ["regra constitucional de teste"],
                        "literal_text": "TEXTO ANTIGO QUE NÃO DEVE SER MOSTRADO"
                    }]
                }, ensure_ascii=False),
                encoding="utf-8"
            )
            importar_word.import_documents(root, "owner/repo", "abc123")
            active = json.loads((root / "data" / "questoes.json").read_text(encoding="utf-8"))
            self.assertEqual(len(active["questions"]), 1)
            self.assertIn("regra constitucional de teste", active["questions"][0]["literal_text"])
            self.assertNotIn("TEXTO ANTIGO", active["questions"][0]["literal_text"])
            self.assertEqual(active["questions"][0]["law_id"], "constituicao-art-5-17")

    def test_missing_required_article_aborts_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_docx(root / "Constitucional" / "art_5ao17.docx", 5, 16)
            with self.assertRaises(ValueError):
                importar_word.import_documents(root, "owner/repo", "abc123")


if __name__ == "__main__":
    unittest.main()
