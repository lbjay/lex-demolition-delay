import hashlib
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build
import compare


class PreviewTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.content = self.root / "citizen-petition"
        self.content.mkdir()
        (self.content / "revisions.json").write_text('{"draft":"2026-01-01","article":"2026-01-02"}')
        self.output = self.content / "preview"

    def test_local_folders_are_not_source_changes(self):
        base = self.root / "base"
        (base / "citizen-petition").mkdir(parents=True)
        self.output.mkdir()
        (self.output / "redline.pdf").write_bytes(b"preview")
        private = self.content / "supporting-docs"
        private.mkdir()
        (private / "motion.md").write_text("private notes")
        self.assertEqual(compare.changed_sources(base, self.root), ["citizen-petition/revisions.json"])

    def test_compare_before_directory_rename(self):
        base = self.root / "base"
        old = base / "content"
        old.mkdir(parents=True)
        (old / "revisions.json").write_bytes((self.content / "revisions.json").read_bytes())
        for folder in (old, self.content):
            (folder / "motion.md").write_text("original")
        self.assertEqual(compare.changed_sources(base, self.root), [])
        (self.content / "motion.md").write_text("revised")
        sources = compare.changed_sources(base, self.root)
        self.assertEqual(sources, ["citizen-petition/motion.md"])
        self.assertEqual(len(compare.date_warnings(base, self.root, sources)), 1)

    def test_tagged_item_names(self):
        for slug in build.validate.PDFS:
            self.assertEqual(build.preview_slug(f"{slug}-v3.1_review-2"), slug)
        for name in ("unknown-v3", "redline-", "redline-../other", "redline-a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                build.preview(self.root, name)
        self.assertFalse(self.output.exists())

    def test_redline_without_other_drafts(self):
        refs = self.root / "references"
        refs.mkdir()
        baseline = json.dumps([dict(key="19-3/A", kind="sub", label="A.",
                                    text="Meet on Monday.", history="")]).encode()
        (refs / "chapter-19.json").write_bytes(baseline)
        (refs / "source.json").write_text(json.dumps({"text_sha256": hashlib.sha256(baseline).hexdigest()}))
        motion = self.content / "motion.md"
        motion.write_text("Move that the Town amend Chapter 19 of the Code of Lexington as follows.\n\n"
                          "1. In § 19-3, strike Subsection A and insert the following.\n\n"
                          "> **A.** Meet on Friday.\n")
        with redirect_stdout(StringIO()) as printed:
            build.preview(self.root, "redline")
        expected = [self.output / "redline.pdf", self.output / "redline.docx"]
        self.assertEqual(printed.getvalue().splitlines(), list(map(str, expected)))
        self.assertCountEqual(self.output.iterdir(), expected)
        self.assertFalse((self.root / "dist").exists())

        previous = [path.read_bytes() for path in expected]
        motion.write_text(motion.read_text().replace("Friday", "Sunday"))
        with redirect_stdout(StringIO()) as printed:
            build.preview(self.root, "redline-v3")
        tagged = [self.output / "redline-v3.pdf", self.output / "redline-v3.docx"]
        self.assertEqual(printed.getvalue().splitlines(), list(map(str, tagged)))
        self.assertCountEqual(self.output.iterdir(), expected + tagged)
        self.assertIn("Sunday", build.validate.pdf_text(tagged[0]))
        self.assertEqual([path.read_bytes() for path in expected], previous)

        with patch.object(build.validate, "documents", side_effect=ValueError("Invalid preview")):
            with self.assertRaisesRegex(ValueError, "Invalid preview"):
                build.preview(self.root, "redline")
        self.assertEqual([path.read_bytes() for path in expected], previous)

    def test_article_ignores_broken_motion_and_preserves_other_previews(self):
        self.output.mkdir()
        chart = self.output / "flowchart.pdf"
        chart.write_bytes(b"previous")
        (self.content / "motion.md").write_text("unfinished")
        source = self.content / "warrant-article.md"
        for version in ("First", "Second"):
            source.write_text(f"# Example\n\n{version} draft.")
            with redirect_stdout(StringIO()):
                build.preview(self.root, "article")
            text = build.validate.pdf_text(self.output / "article.pdf")
            self.assertIn(version, text)
            self.assertIn("2026-01-02", text)
            self.assertEqual(chart.read_bytes(), b"previous")
