import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import chapter
import combined_motion
import compare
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
        self.assertIn("19-8/D", by_key)
        self.assertFalse(any(key.startswith("19-9") for key in by_key))

    def amend_edited(self, old, new, count=1):
        """Amend the baseline using the current motion with one Markdown edit."""
        motion = (ROOT / "content/motion.md").read_text()
        self.assertEqual(motion.count(old), count, old)
        path = self.path / "motion.md"
        path.write_text(motion.replace(old, new))
        _, steps = combined_motion.parse(path)
        blocks = chapter.load_baseline(ROOT / "references")
        before = [b.reading(False) for b in blocks]
        chapter.amend(blocks, steps)
        self.assertEqual([b.reading(False) for b in blocks if b.old is not None], before)
        return {b.key: b for b in blocks}

    def test_structural_edits(self):
        motion = (ROOT / "content/motion.md").read_text()
        subsection_d = motion[motion.index("\n>\n> **D.** When this section takes effect"):]
        by_key = self.amend_edited(subsection_d, "\n")
        self.assertNotIn("19-8/D", by_key)
        self.assertIn("19-8/C", by_key)

        inventory_start = motion.rindex("\n\n", 0, motion.index("Strike § 19-8 in its entirety"))
        by_key = self.amend_edited(motion[inventory_start:], "\n")
        self.assertEqual(by_key["19-8/1"].new, by_key["19-8/1"].old)
        self.assertNotIn("19-8/A", by_key)

        first = motion[motion.index("   a. In paragraph A"):motion.index("   c. Strike paragraph C")]
        later = first[first.index("   b."):].replace("   b.", "   a.") + "   b."
        by_key = self.amend_edited(first + "   c.", later)
        self.assertEqual(by_key["19-2/SB/A"].new, by_key["19-2/SB/A"].old)
        self.assertIsNone(by_key["19-2/SB/C"].new)

        by_key = self.amend_edited("> **B.** Prior to inclusion of", "> **B.** Before inclusion of")
        self.assertIsNone(by_key["19-8/1"].new)
        self.assertTrue(by_key["19-8/B"].new.startswith("Before inclusion"))

    def test_rejected_edits(self):
        cases = {
            "not in REVIEWED": ("strike Subsection A and", "strike Subsection B and"),
            "exactly once": ("strike “if he has not received”", "strike “if she has not received”"),
            "Expected subsection C": ("> **C.** Inclusion takes effect", "> **D.** Inclusion takes effect"),
            "already defined": ("> **STATE INVENTORY** —", "> **DEMOLITION** —"),
        }
        for message, (old, new) in cases.items():
            with self.subTest(message), self.assertRaisesRegex(ValueError, rf"Instruction \d+ .*{message}"):
                self.amend_edited(old, new)

    def test_revision_date_warnings(self):
        roots = []
        for name, article, draft in (("base", "a", "2026-12-14"), ("head", "b", "2026-12-14")):
            root = self.path / name
            (root / "content").mkdir(parents=True)
            (root / "references").mkdir()
            (root / "content/warrant-article.md").write_text(article)
            (root / "content/motion.md").write_text(name)
            (root / "content/revisions.json").write_text(
                f'{{"draft": "{draft}", "article": "2026-12-15"}}')
            roots.append(root)
        sources = compare.changed_sources(*roots)
        self.assertEqual(sources, ["content/motion.md", "content/warrant-article.md"])
        warnings = compare.date_warnings(*roots, sources)
        self.assertEqual(len(warnings), 2)
        (roots[1] / "content/revisions.json").write_text('{"draft": "2026-12-16", "article": "2026-12-16"}')
        self.assertEqual(compare.date_warnings(*roots, compare.changed_sources(*roots)), [])
