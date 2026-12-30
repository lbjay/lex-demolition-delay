import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import chapter
import chapter_layout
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

    def test_summary_paragraphs(self):
        source = self.path / "summary.md"
        summary = ("# Summary\n\nIntro\n\n## 1. First\n\nA\n\n"
                   "## 2. Second\n\nB\n\nC\n\n## 3. Third\n\nD")
        source.write_text(summary)
        _, parts = documents.parse_prose(source, summary=True)
        self.assertEqual(parts[4:6], [("body", "B"), ("body", "C")])

        for broken in (summary.replace("Intro\n\n", ""), summary.replace("B\n\nC\n\n", ""),
                       summary.replace("3. Third", "4. Third"), summary + "\n\n## 4. Extra\n\nE"):
            with self.subTest(broken=broken):
                source.write_text(broken)
                with self.assertRaises(ValueError):
                    documents.parse_prose(source, summary=True)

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

    def test_chart_comparison(self):
        path = self.path / "chart.md"
        source = ("# Fixture\n\n```mermaid\nflowchart TD\nA-->B\n```\n\n"
                  "| Step | Today | Proposed |\n| --- | --- | --- |\n"
                  "| 1 | Old | New |\n| 2 | A & B | C |\n| 3 | Before | <after> |")
        path.write_text(source)
        rows = website.chart_source(path)[3]
        self.assertEqual(len(rows), 4)
        self.assertIn("A &amp; B", website.comparison(rows))
        self.assertIn("&lt;after&gt;", website.comparison(rows))
        path.write_text(source + "\n\nSources & notes")
        rows, note = website.chart_source(path)[3:]
        self.assertTrue(website.comparison(rows, note).endswith("Sources &amp; notes</p>"))
        for broken in (source.replace("| C |", "|"), source + "\n\nNote\n\nExtra", source.rsplit("\n", 1)[0]):
            path.write_text(broken)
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
        _, steps = combined_motion.parse(ROOT / "citizen-petition/motion.md")
        blocks = chapter.load_baseline(ROOT / "references")
        before = [b.reading(False) for b in blocks]
        chapter.amend(blocks, steps)
        self.assertEqual([b.reading(False) for b in blocks if b.old is not None], before)
        by_key = {b.key: b for b in blocks}
        intro = by_key["19-2/SIGNIFICANT BUILDING"]
        self.assertEqual(intro.new, intro.old.replace("building or portion thereof", "building"))
        self.assertNotIn("portion", intro.new)
        self.assertIsNone(by_key["19-2/SB/C"].new)
        self.assertEqual(by_key["19-2/SB/A"].new, by_key["19-2/SB/A"].old)
        self.assertEqual(
            by_key["19-2/SB/B"].new,
            "Is included in the Cultural Resources Inventory prepared by the Commission "
            "and is identified in a Massachusetts Cultural Resource Information System form "
            "that describes the historic or architectural significance of the building or of an "
            "area that includes it.",
        )
        self.assertNotIn("19-2/STATE INVENTORY", by_key)
        changed = {b.key for b in blocks if b.key.startswith("19-3/") and b.new != b.old}
        self.assertEqual(changed, {"19-3/A", "19-3/G", "19-3/H"})
        self.assertIsNone(by_key["19-3/G"].old)
        self.assertIsNone(by_key["19-3/H"].old)
        after_f = blocks.index(by_key["19-3/F(3)"]) + 1
        self.assertEqual([b.key for b in blocks[after_f:after_f + 2]], ["19-3/G", "19-3/H"])
        self.assertEqual(
            by_key["19-8"].new,
            "Notice and criteria for inclusion in the Cultural Resources Inventory.",
        )
        notice = by_key["19-8/1"]
        self.assertEqual(
            notice.new,
            notice.old.replace("building or portion thereof", "building")
            + " The Commission may add a building to the Cultural "
            "Resources Inventory only if it finds the building to be historically "
            "or architecturally significant in terms of period, style, method of building construction, "
            "or association with a famous architect or builder.",
        )
        self.assertFalse(any(key.startswith("19-9") for key in by_key))

    def amend_edited(self, old, new, count=1):
        """Amend the baseline using the current motion with one Markdown edit."""
        motion = (ROOT / "citizen-petition/motion.md").read_text()
        self.assertEqual(motion.count(old), count, old)
        return self.apply_motion(motion.replace(old, new))

    def apply_motion(self, motion):
        path = self.path / "motion.md"
        path.write_text(motion)
        _, steps = combined_motion.parse(path)
        blocks = chapter.load_baseline(ROOT / "references")
        before = [b.reading(False) for b in blocks]
        chapter.amend(blocks, steps)
        self.assertEqual([b.reading(False) for b in blocks if b.old is not None], before)
        return {b.key: b for b in blocks}

    def test_structural_edits(self):
        motion = (ROOT / "citizen-petition/motion.md").read_text()
        first = motion[motion.index("   b. In paragraph B"):motion.index("   c. Strike paragraph C")]
        by_key = self.amend_edited(first + "   c.", "   b.")
        self.assertEqual(by_key["19-2/SB/B"].new, by_key["19-2/SB/B"].old)
        self.assertIsNone(by_key["19-2/SB/C"].new)

    def test_marked_paragraph_alignment(self):
        """Strikes and underlines on wrapped lines must start at the paragraph's indent."""
        text = "Example provision text. " * 20
        for block in (chapter.Block("1", "def_item", "C.", text, None),
                      chapter.Block("2", "def_item", "", None, text, new_label="C.")):
            with self.subTest(block=block.key):
                self.check_mark_alignment(block)

    def check_mark_alignment(self, block):
        paragraph = chapter_layout.redline_paragraph(block, chapter_layout.styles())
        canvas = Canvas(str(self.path / "marks.pdf"))
        starts = []
        canvas.line = lambda x1, y1, x2, y2: starts.append((round(y1, 1), x1))
        paragraph.wrapOn(canvas, 300, 700)
        paragraph.drawOn(canvas, 0, 0)
        lines = {}
        for y, x in starts:
            lines[y] = min(x, lines.get(y, x))
        self.assertGreater(len(lines), 2)
        for x in lines.values():
            self.assertAlmostEqual(x, 18, places=1)

    def test_section_replacement(self):
        motion = """Move that the Town amend Chapter 19.

1. Strike § 19-8 in its entirety and insert the following.

> **§ 19-8. Example.**
>
> **A.** Example provision.
>
> **B.** Prior to inclusion of a building, give notice.
>
> **C.** Record the date.
"""
        by_key = self.apply_motion(motion)
        self.assertEqual(by_key["19-8/1"].new_label, "B.")
        self.assertIn("19-8/C", by_key)
        with self.assertRaisesRegex(ValueError, "Expected subsection C"):
            self.apply_motion(motion.replace("**C.**", "**D.**"))

        by_key = self.apply_motion(motion.replace("Prior to inclusion of", "Before inclusion of"))
        self.assertIsNone(by_key["19-8/1"].new)
        self.assertTrue(by_key["19-8/B"].new.startswith("Before inclusion"))

    def test_rejected_edits(self):
        cases = {
            "not in REVIEWED": ("strike Subsection A and", "strike Subsection B and"),
            "exactly once": ("strike “including those buildings", "strike “including those sites"),
            "in the first sentence": (
                "In the first sentence, strike “building or portion thereof”",
                "In the first sentence, strike “Said notice”",
            ),
            "already defined": (
                "After § 19-3F, insert the following subsection.\n\n> **G. Change of ownership.**",
                "In § 19-2, insert the following definitions in alphabetical order.\n\n> **DEMOLITION** —",
            ),
        }
        for message, (old, new) in cases.items():
            with self.subTest(message), self.assertRaisesRegex(ValueError, rf"Instruction \d+ .*{message}"):
                self.amend_edited(old, new)

    def test_revision_date_warnings(self):
        roots = []
        for name, article, draft in (("base", "a", "2026-12-14"), ("head", "b", "2026-12-14")):
            root = self.path / name
            (root / "citizen-petition").mkdir(parents=True)
            (root / "references").mkdir()
            (root / "citizen-petition/warrant-article.md").write_text(article)
            (root / "citizen-petition/motion.md").write_text(name)
            (root / "citizen-petition/revisions.json").write_text(
                f'{{"draft": "{draft}", "article": "2026-12-15"}}')
            roots.append(root)
        sources = compare.changed_sources(*roots)
        self.assertEqual(sources, ["citizen-petition/motion.md", "citizen-petition/warrant-article.md"])
        warnings = compare.date_warnings(*roots, sources)
        self.assertEqual(len(warnings), 2)
        (roots[1] / "citizen-petition/revisions.json").write_text('{"draft": "2026-12-16", "article": "2026-12-16"}')
        self.assertEqual(compare.date_warnings(*roots, compare.changed_sources(*roots)), [])
