"""Parse numbered motion instructions and render a shared PDF and Word story."""

import html
import re
import sys
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate

from docx_story import write_docx


@dataclass
class Step:
    text: str
    body: list[tuple[str, str]] = field(default_factory=list)  # "alpha" or "quote"

    def paragraphs(self, kind="quote"):
        if not self.body or any(k != kind for k, _ in self.body):
            sys.exit(f"Expected {kind} paragraphs under {self.text!r}")
        return [text for _, text in self.body]


def parse(path: Path):
    """Read the opening and numbered instructions in their written order."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("Move that "):
        sys.exit(f"{path.name}: expected a motion opening")
    if any(re.search(r"https?://|\]\(|<|\[\[", line) for line in lines):
        raise ValueError("Motion must be link-free plain Markdown")
    steps = []
    quote = []

    def flush():
        if quote:
            steps[-1].body.append(("quote", " ".join(quote)))
            quote.clear()

    for line in lines[1:]:
        if not line.strip():
            continue
        if m := re.match(r"^>\s?(.*)$", line):
            if not steps:
                sys.exit(f"{path.name}: quoted text before any instruction")
            if m.group(1).strip():
                quote.append(m.group(1).strip())
            else:
                flush()
            continue
        flush()
        if m := re.match(r"^(\d+)\.\s+(.*)$", line):
            if int(m.group(1)) != len(steps) + 1:
                sys.exit(f"{path.name}: expected instruction {len(steps) + 1}")
            steps.append(Step(m.group(2)))
        elif m := re.match(r"^\s+([a-z])\.\s+(.*)$", line):
            if not steps or m.group(1) != chr(97 + len(steps[-1].body)):
                sys.exit(f"{path.name}: unexpected sub-step {line!r}")
            steps[-1].body.append(("alpha", m.group(2)))
        else:
            sys.exit(f"{path.name}: unrecognized line {line!r}")
    flush()
    if not steps:
        sys.exit(f"{path.name}: no instruction found")
    return lines[0], steps


def markup(text):
    """Escape text and convert **bold** spans to ReportLab bold tags."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text))


def styles():
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=10.5, leading=13.5,
                          spaceAfter=6, alignment=TA_LEFT)
    quote = ParagraphStyle("quote", parent=body, leftIndent=36, rightIndent=18, allowWidows=False)
    return {
        "kicker": ParagraphStyle("kicker", fontName="Helvetica-Bold", fontSize=8.5, spaceAfter=8),
        "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20, leading=24, spaceAfter=4),
        "legend": ParagraphStyle("legend", fontName="Helvetica", fontSize=9, leading=12, spaceAfter=14),
        "opening": ParagraphStyle("opening", parent=body, fontName="Times-Bold", spaceAfter=10),
        "step": ParagraphStyle("step", parent=body, leftIndent=18, firstLineIndent=-18, spaceBefore=4,
                               keepWithNext=True),
        "alpha": ParagraphStyle("alpha", parent=body, leftIndent=36, firstLineIndent=-18,
                                keepWithNext=True),
        "quote": quote,
        "quote_alpha": ParagraphStyle("quote_alpha", parent=quote, leftIndent=54),
    }


def story(opening, steps, s, heading, legend):
    out = [
        Paragraph(html.escape(heading), s["kicker"]),
        Paragraph("Combined motion", s["title"]),
        Paragraph(html.escape(legend), s["legend"]),
        Paragraph(html.escape(opening), s["opening"]),
    ]
    for n, step in enumerate(steps, 1):
        out.append(Paragraph(f"{n}.&nbsp;&nbsp;{markup(step.text)}", s["step"]))
        alpha = 0
        for kind, text in step.body:
            if kind == "alpha":
                alpha += 1
                out.append(Paragraph(f"{chr(96 + alpha)}.&nbsp;&nbsp;{markup(text)}", s["alpha"]))
            else:
                style = "quote_alpha" if re.match(r"^\*\*\([a-z]\)\*\* ", text) else "quote"
                out.append(Paragraph(markup(text), s[style]))
    return out


def footer(label, canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(HexColor("#6b6b6b"))
    canvas.drawString(0.75 * inch, 0.5 * inch, label)
    canvas.drawRightString(letter[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


def write_pair(base: Path, title: str, paragraphs: list[Paragraph], label: str):
    """Write both formats before ReportLab consumes the paragraph list."""
    write_docx(base.with_suffix(".docx"), title, paragraphs, label)
    write_pdf(base.with_suffix(".pdf"), title, paragraphs, label)


def write_pdf(path, title, paragraphs, label):
    doc = SimpleDocTemplate(str(path), pagesize=letter, title=title,
                            leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.75 * inch, bottomMargin=0.85 * inch)
    on_page = partial(footer, label)
    doc.build(list(paragraphs), onFirstPage=on_page, onLaterPages=on_page)
