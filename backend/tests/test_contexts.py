import tempfile
import unittest
from pathlib import Path

from app.contexts.diagram_generation.domain.tree_normalization import sanitize_tree
from app.contexts.document_ingestion.domain import document_types
from app.contexts.knowledge_annotation.domain import markup
from app.contexts.knowledge_annotation.domain.wikilinks import rewrite_wikilinks
from app.contexts.workspace_catalog.domain import file_catalog


class KnowledgeAnnotationTests(unittest.TestCase):
    def test_extracts_tags_and_wikilinks_without_code_blocks(self) -> None:
        text = """# Heading
memo #alpha [[Target|alias]]
```python
#ignored [[Ignored]]
```
more #베타-tag [[Target]]
"""

        self.assertEqual(markup.extract_tags(text), ["alpha", "베타-tag"])
        self.assertEqual(markup.extract_wikilinks(text), ["Target", "Ignored"])

    def test_rewrites_wikilinks_preserving_aliases(self) -> None:
        rewritten, count = rewrite_wikilinks("[[Old|alias]] and [[other]]", "old", "New")

        self.assertEqual(rewritten, "[[New|alias]] and [[other]]")
        self.assertEqual(count, 1)


class WorkspaceCatalogTests(unittest.TestCase):
    def test_scans_supported_files_and_marks_converted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text("# Note", encoding="utf-8")
            (root / "draft.docscope.md").write_text("generated", encoding="utf-8")
            (root / "image.png").write_text("skip", encoding="utf-8")
            (root / "sub").mkdir()
            (root / "sub" / "slides.pptx").write_bytes(b"pptx")

            files = file_catalog.scan(root, converted_paths={"note.md"})

        self.assertEqual([f["rel_path"] for f in files], ["note.md", "sub/slides.pptx"])
        self.assertTrue(files[0]["converted"])
        self.assertFalse(files[1]["converted"])


class DocumentIngestionTests(unittest.TestCase):
    def test_document_type_sets_match_diagram_candidates(self) -> None:
        self.assertIn("md", document_types.MARKDOWN_TYPES)
        self.assertIn("pdf", document_types.EXPORTABLE_TYPES)
        self.assertEqual(
            document_types.DIAGRAM_CANDIDATE_TYPES,
            document_types.MARKDOWN_TYPES | document_types.EXPORTABLE_TYPES,
        )


class DiagramGenerationTests(unittest.TestCase):
    def test_sanitize_tree_normalizes_child_strings(self) -> None:
        tree = sanitize_tree({"title": 123, "children": [" child ", {"title": "Nested"}]}, "Fallback")

        self.assertEqual(tree["title"], "123")
        self.assertEqual(tree["children"][0]["title"], "child")
        self.assertEqual(tree["children"][1]["title"], "Nested")


if __name__ == "__main__":
    unittest.main()
