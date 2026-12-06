import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document

from scripts import monitor


class WordSourceTests(unittest.TestCase):
    def make_docx(self, path: Path, content: str) -> None:
        document = Document()
        for line in content.splitlines():
            document.add_paragraph(line)
        document.save(path)

    def test_extracts_paragraphs_from_docx(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lei-999-2024.docx"
            self.make_docx(
                path,
                "LEI Nº 999, DE 1º DE JANEIRO DE 2024.\n"
                "Art. 1º Esta Lei estabelece uma regra de teste com texto suficiente.\n"
                "§ 1º O disposto neste artigo será aplicado conforme a lei.\n"
                "I - primeiro requisito;\n"
                "a) condição específica."
            )
            text = monitor.extract_docx_text(path)
            self.assertIn("Art. 1º", text)
            self.assertIn("§ 1º", text)
            self.assertIn("I -", text)
            self.assertIn("a)", text)

    def test_existing_docx_overrides_external_fetch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lei-999-2024.docx"
            self.make_docx(
                path,
                "LEI Nº 999, DE 1º DE JANEIRO DE 2024.\n"
                "Art. 1º Esta Lei estabelece a primeira regra de teste.\n"
                "Art. 2º Esta Lei estabelece a segunda regra de teste."
            )
            law = {
                "id": "lei-999-2024",
                "title": "Lei nº 999/2024",
                "category": "Lei",
                "url": "https://example.org/lei-999-2024",
                "include_articles": ["Art. 1", "Art. 2"],
                "require_all_articles": True,
            }
            with patch.object(monitor, "WORD_SOURCES", Path(directory)):
                with patch.object(monitor, "fetch_text_with_diagnostics") as external_fetch:
                    text, source_url, diagnostics = monitor.fetch_law_text(law)

            external_fetch.assert_not_called()
            self.assertIn("primeira regra", text)
            self.assertIn("github.com/Pablopinheiroo/inss-legislacao-viva/blob/main/fontes-word/lei-999-2024.docx", source_url)
            self.assertEqual(diagnostics["source_kind"], monitor.WORD_SOURCE_KIND)
            self.assertEqual(diagnostics["source_status"], "arquivo_word")

            snapshot = monitor.make_snapshot(
                text, law, source_url, "2026-12-06T00:00:00Z",
                diagnostics["source_kind"],
                diagnostics["source_name"],
                diagnostics["source_revision"],
                diagnostics["source_version_url"],
            )
            self.assertEqual(snapshot["article_count"], 2)
            self.assertEqual(snapshot["source_kind"], "arquivo_word_usuario")

    def test_constitution_word_excerpt_imports_only_articles_present_in_edital_cut(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "constituicao-1988.docx"
            self.make_docx(
                path,
                "CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988.\n"
                "Art. 5º Todos são iguais perante a lei.\n"
                "I - homens e mulheres são iguais em direitos e obrigações.\n"
                "Art. 6º São direitos sociais a educação e a saúde.\n"
                "Art. 7º São direitos dos trabalhadores urbanos e rurais."
            )
            law = {
                "id": "constituicao-1988",
                "title": "Constituição Federal de 1988",
                "category": "Constituição",
                "url": "https://example.org/constituicao",
                "include_articles": ["Art. 5", "Art. 6", "Art. 7", "Art. 37", "Art. 149"],
                "require_all_articles": True,
            }
            with patch.object(monitor, "WORD_SOURCES", Path(directory)):
                text, source_url, diagnostics = monitor.fetch_law_text(law)
            snapshot = monitor.make_snapshot(
                text, law, source_url, "2026-12-06T00:00:00Z",
                diagnostics["source_kind"],
                diagnostics["source_name"],
                diagnostics["source_revision"],
                diagnostics["source_version_url"],
            )
            self.assertEqual(set(snapshot["articles"]), {"Art. 5", "Art. 6", "Art. 7"})
            self.assertEqual(snapshot["article_count"], 3)

    def test_invalid_word_does_not_fall_back_to_external_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lei-999-2024.docx"
            path.write_bytes(b"not a docx")
            law = {
                "id": "lei-999-2024",
                "title": "Lei nº 999/2024",
                "category": "Lei",
                "url": "https://example.org/lei-999-2024",
            }
            with patch.object(monitor, "WORD_SOURCES", Path(directory)):
                with patch.object(monitor, "fetch_text_with_diagnostics") as external_fetch:
                    with self.assertRaises(ValueError):
                        monitor.fetch_law_text(law)
            external_fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
