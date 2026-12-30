"""Generate the formal downloads and the summary from the reviewed sources."""

import html
import re

from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph

import chapter_layout as layout
import combined_motion as motion
from chapter import amend, load_baseline
from combined_motion import markup, write_pair

KICKER = "LEXINGTON / 2027 ANNUAL TOWN MEETING"


def parse_prose(path, summary=False):
    """Read the petition's deliberately small title, heading and paragraph format."""
    title, *blocks = re.split(r"\n\s*\n", path.read_text().strip())
    if not re.fullmatch(r"# [^\n]+", title) or not blocks:
        raise ValueError(f"Missing title or body in {path.name}")
    parts = []
    for block in blocks:
        if summary and re.fullmatch(r"## [^\n]+", block):
            parts.append(("heading", block[3:]))
        elif re.search(r"(?m)^\s*(?:[#>]|[-*+]\s|\d+\.\s)|\]\(|https?://|<|\x60", block):
            raise ValueError(f"Unsupported Markdown in {path.name}")
        else:
            parts.append(("body", " ".join(block.splitlines())))
    if summary:
        kinds = " ".join(kind for kind, _ in parts)
        if not re.fullmatch(r"body(?: heading(?: body)+){3}", kinds):
            raise ValueError("Expected an introduction and three summary sections")
        headings = (text for kind, text in parts if kind == "heading")
        for i, heading in enumerate(headings, 1):
            if not heading.startswith(f"{i}. "):
                raise ValueError("Unexpected summary numbering")
    return title[2:], parts


def prose_story(title, parts, *, body_leading=15.5):
    styles = motion.styles()
    styles["heading"] = ParagraphStyle("heading", fontName="Helvetica-Bold", fontSize=12,
                                       leading=15, spaceBefore=8, spaceAfter=6, keepWithNext=True)
    styles["body"] = ParagraphStyle("body", fontName="Times-Roman", fontSize=11.5,
                                    leading=body_leading, spaceAfter=10, alignment=TA_JUSTIFY)
    styles["title"].spaceAfter = 14
    return [Paragraph(KICKER, styles["kicker"]), Paragraph(html.escape(title), styles["title"]),
            *(Paragraph(markup(text), styles[kind]) for kind, text in parts)]


def write_dated_pair(base, title, paragraphs, revision):
    """Keep the revision date with the last paragraph in both formats."""
    last = paragraphs[-1]
    last.style = ParagraphStyle("last", parent=last.style, keepWithNext=True)
    style = ParagraphStyle("revision", fontName="Times-Bold", fontSize=12, leading=14, spaceBefore=10)
    date = Paragraph(f"({revision.month}/{revision.day}/{revision.year})", style)
    write_pair(base, title, [*paragraphs, date], f"{title} · working draft")


def generate(root, out, revision, article_revision, *, only=None):
    content = root / "citizen-petition"
    summary = None
    if only in (None, "article"):
        title, parts = parse_prose(content / "warrant-article.md")
        write_pair(out / "article", title, prose_story(title, parts),
                   f"Warrant article · working draft · {article_revision}")
    if only in (None, "summary"):
        summary = parse_prose(content / "summary.md", summary=True)
        motion.write_pdf(out / "summary.pdf", summary[0], prose_story(*summary, body_leading=14.5),
                         f"Summary of changes · working draft · {revision}")
    if only in ("article", "summary"):
        return summary, None

    opening, steps = motion.parse(content / "motion.md")
    if opening != "Move that the Town amend Chapter 19 of the Code of Lexington as follows.":
        raise ValueError("Review the motion opening")
    chapter = load_baseline(root / "references")
    amend(chapter, steps)
    if only in (None, "motion"):
        paragraphs = motion.story(opening, steps, motion.styles(), KICKER,
                                  "Presented as one motion for a single vote, in the order of the "
                                  "Chapter 19 text it changes.")
        write_dated_pair(out / "motion", "Combined Motion", paragraphs, revision)

    s = layout.styles()
    for name, title, legend, render in (
        ("redline", "Chapter 19 redline",
         f"Current Chapter 19 with the proposed changes · {layout.deleted('Deleted text')} · "
         f"{layout.added('Added text')}", layout.redline_paragraph),
        ("amended-bylaw", "Chapter 19 as amended",
         "Chapter 19 with the proposed changes incorporated. Bracketed history notes "
         "are those of the current Code; notes for the 2027 amendments are not shown.",
         layout.amended_paragraph),
    ):
        if only is not None and name != only:
            continue
        paragraphs = [Paragraph(KICKER, s["kicker"]), Paragraph(title, s["title"]),
                      Paragraph(legend, s["legend"])]
        paragraphs += layout.chapter_story(chapter, s, lambda b: render(b, s))
        if name == "redline":
            write_dated_pair(out / name, title, paragraphs, revision)
        else:
            write_pair(out / name, title, paragraphs, f"{title} · working draft · {revision}")
    return summary, chapter
