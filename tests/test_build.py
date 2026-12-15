import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import chapter
import combined_motion
import documents
import validate
import website


class BuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def test_synthetic_prose(self):
        source = self.path / "source.md"
        source.write_text("# Test heading\n\n**Example** language.\n")
        title, parts = documents.parse_prose(source)
        story = documents.prose_story(title, parts)
        combined_motion.write_pair(self.path / "example", title, story, "Trial")
        self.assertIn("Example language.", validate.pdf_text(self.path / "example.pdf"))
        self.assertEqual(len(validate.word_paragraphs(self.path / "example.docx")), 3)
        source.write_text("# Test\n\n> Block quote\n")
        with self.assertRaises(ValueError):
            documents.parse_prose(source)

    def test_ambiguous_and_missing_targets(self):
        block = chapter.Block("example", "sub", "A.", "one one", "one one")
        for phrase in ("one", "two"):
            with self.assertRaises(ValueError):
                chapter.substitute(block, phrase, "three")
        with self.assertRaises(ValueError):
            chapter.amend([block], [])

    def test_skip_and_link(self):
        source = self.path / "motion.md"
        for line in ["2. Skip one.", "1. See https://example.org"]:
            source.write_text("Move that the club vote.\n" + line)
            with self.assertRaises((SystemExit, ValueError)):
                combined_motion.parse(source)

    def test_invalid_chart(self):
        path = self.path / "chart.md"
        path.write_text("# Fixture\n\n" + chr(96)*3 + "mermaid\nflowchart TD\nA-->B\n" + chr(96)*3)
        self.assertEqual(website.chart_source(path)[0], "Fixture")
        path.write_text(path.read_text() + "\n\nExtra notes")
        with self.assertRaises(ValueError):
            website.chart_source(path)

    def test_reject_extra_and_private(self):
        (self.path / "extra").write_text("extra")
        with self.assertRaises(ValueError):
            validate.files(self.path)
        with self.assertRaises(ValueError):
            validate.public_text("file:///example")
        with self.assertRaises(ValueError):
            validate.public_text("See ../draft.md")

    def test_word_metadata(self):
        path = self.path / "trial.docx"
        with ZipFile(path, "w") as z:
            for name in ["[Content_Types].xml", "_rels/.rels", "word/footer1.xml",
                         "word/_rels/document.xml.rels", "word/document.xml"]:
                z.writestr(name, "<test/>")
            z.writestr("docProps/core.xml", "<test>file:///example</test>")
        with self.assertRaisesRegex(ValueError, "private"):
            validate.word_paragraphs(path)

    def test_baseline_checksum(self):
        (self.path / "chapter-19.json").write_text("[]")
        (self.path / "source.json").write_text('{"text_sha256":"invalid"}')
        with self.assertRaisesRegex(ValueError, "transcription"):
            chapter.load_baseline(self.path)

    def test_motion_instructions(self):
        _, steps = combined_motion.parse(ROOT / "content/motion.md")
        blocks = chapter.load_baseline(ROOT / "references")
        before = [b.reading(False) for b in blocks]
        chapter.amend(blocks, steps)
        self.assertEqual([b.reading(False) for b in blocks if b.old is not None], before)
        by_key = {b.key: b for b in blocks}
        self.assertIsNone(by_key["19-2/SB/C"].new)
        self.assertNotIn("pending application", by_key["19-2/SB/A"].new)
        self.assertTrue(by_key["19-2/SB/B"].new.endswith("under § 19-8."))
        for key in ("19-3/C", "19-3/F(1)", "19-3/F(2)"):
            self.assertEqual(by_key[key].new.count("Building Commissioner"),
                             1 + by_key[key].old.count("Building Commissioner"))
        self.assertEqual(by_key["19-8/1"].new_label, "B.")
        self.assertIn("[notice period]", by_key["19-9/B"].new)

    def test_changed_targets_and_subparts(self):
        for change in ("heading", "subpart"):
            _, steps = combined_motion.parse(ROOT / "content/motion.md")
            if change == "heading":
                steps[3].text = steps[3].text.replace("Subsection A", "Subsection B")
            else:
                steps[1].body.pop(0)
            with self.assertRaises(ValueError):
                chapter.amend(chapter.load_baseline(ROOT / "references"), steps)
