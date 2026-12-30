"""Render a full Chapter 19 from the paired old and new provisions."""

import difflib
import html
import re

from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph

from combined_motion import markup


def deleted(text):
    return f"<strike>{html.escape(text)}</strike>"


def added(text):
    return f"<u>{html.escape(text)}</u>"


def marked_paragraph(content, tag, style):
    # ReportLab 5.1.0 loses the indent on wrapped strikes and underlines
    # when there is only one run. Split plain paragraphs into two runs.
    if "<" not in content and " " in content:
        content = content.replace(" ", f" </{tag}><{tag}>", 1)
    return Paragraph(f"<{tag}>{content}</{tag}>", style)


def tokens(text):
    """Split text into words and punctuation, each keeping its trailing space."""
    return re.findall(r"[\w§'’-]+\s*|[^\w\s]\s*", text)


def word_diff(old, new, min_equal_words=2):
    """Return ReportLab markup showing word-level deletions and additions.

    A matching run of fewer than min_equal_words words between two changes is
    folded into the surrounding change so the redline reads as phrases.
    """
    a, b = tokens(old), tokens(new)
    matcher = difflib.SequenceMatcher(None, [t.strip() for t in a], [t.strip() for t in b], autojunk=False)
    chunks = [(op == "equal", a[i1:i2], b[j1:j2]) for op, i1, i2, j1, j2 in matcher.get_opcodes()]

    merged = []
    for i, (equal, old_part, new_part) in enumerate(chunks):
        words = sum(1 for t in new_part if re.match(r"[\w§]", t))
        between_changes = 0 < i < len(chunks) - 1
        if equal and between_changes and words < min_equal_words:
            equal = False
        if merged and not equal and not merged[-1][0]:
            merged[-1] = (False, merged[-1][1] + old_part, merged[-1][2] + new_part)
        else:
            merged.append((equal, old_part, new_part))

    out = []
    for equal, old_part, new_part in merged:
        if equal:
            out.append(html.escape("".join(new_part)))
            continue
        old_text, new_text = "".join(old_part), "".join(new_part)
        trailing = " " if old_text.endswith(" ") or new_text.endswith(" ") else ""
        first = (old_text.strip() or new_text.strip())[:1]
        if out and out[-1] and not out[-1].endswith(" ") and re.match(r"[\w§]", first):
            out.append(" ")
        if old_text.strip():
            space = " " if re.match(r"[\w§]", new_text.strip()[:1]) else ""
            out.append(deleted(old_text.strip()) + space)
        if new_text.strip():
            out.append(added(new_text.strip()))
        out.append(trailing)
    return "".join(out)


def styles():
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=10.5, leading=13,
                          spaceAfter=5, alignment=TA_LEFT, allowWidows=False)
    s = {
        "kicker": ParagraphStyle("kicker", fontName="Helvetica-Bold", fontSize=8.5, spaceAfter=8),
        "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20, leading=24, spaceAfter=4),
        "legend": ParagraphStyle("legend", fontName="Helvetica", fontSize=9, leading=12, spaceAfter=14),
        "chapter": ParagraphStyle("chapter", fontName="Helvetica-Bold", fontSize=14, leading=18,
                                  alignment=TA_CENTER, spaceAfter=2),
        "article": ParagraphStyle("article", fontName="Helvetica-Bold", fontSize=11, leading=14,
                                  alignment=TA_CENTER, spaceBefore=8, spaceAfter=10),
        "note": ParagraphStyle("note", parent=body, fontName="Times-Italic", fontSize=9.5,
                               alignment=TA_CENTER, spaceBefore=6),
        "section": ParagraphStyle("section", fontName="Helvetica-Bold", fontSize=12, leading=15,
                                  spaceBefore=8, spaceAfter=6, keepWithNext=True),
        "text": body,
        "def": body,
        "def_text": body,
        "sub": body,
        "def_item": ParagraphStyle("def_item", parent=body, leftIndent=18),
        "num": ParagraphStyle("num", parent=body, leftIndent=18),
        "alpha": ParagraphStyle("alpha", parent=body, leftIndent=36),
    }
    return s


def history_markup(history, kind):
    if not history:
        return ""
    if kind == "section":
        return f' <font name="Helvetica" size="9">{html.escape(history)}</font>'
    return f" {html.escape(history)}"


def compose(block, label, text, kind):
    """Join an already-marked-up label and text in the form used for the block's kind."""
    if kind == "def":
        return f"<b>{label}</b> — {text}"
    if kind == "section":
        return f"{label} {text}"
    return f"{label} {text}" if label else text


def redline_paragraph(block, s):
    kind = block.kind
    history = history_markup(block.history, kind)
    if block.old is None:
        label = html.escape(block.new_label)
        return marked_paragraph(compose(block, label, markup(block.new), kind), "u", s[kind])
    if block.new is None:
        plain = f"{block.label} — {block.old}" if kind == "def" else f"{block.label} {block.old}".strip()
        return marked_paragraph(html.escape(f"{plain} {block.history}".strip()), "strike", s[kind])
    if block.new_label != block.label:
        label = f"{deleted(block.label)} {added(block.new_label)}" if block.label else added(block.new_label)
    else:
        label = html.escape(block.label)
    text = word_diff(block.old, block.new) if block.old != block.new else html.escape(block.old)
    return Paragraph(compose(block, label, text, kind) + history, s[kind])


def amended_paragraph(block, s):
    if block.new is None:
        return None
    kind = block.kind
    text = markup(block.new)
    return Paragraph(compose(block, html.escape(block.new_label), text, kind)
                     + history_markup(block.history if block.old is not None else "", kind), s[kind])


def chapter_story(chapter, s, render):
    story = [Paragraph("Chapter 19", s["chapter"]), Paragraph("BUILDINGS, DEMOLITION OF", s["chapter"])]
    for block in chapter:
        if block.kind == "article":
            story += [Paragraph(f"{block.label}<br/>{html.escape(block.old)}<br/>"
                                f'<font name="Helvetica" size="9">{html.escape(block.history)}</font>',
                                s["article"])]
        elif block.kind == "note":
            story.append(Paragraph(html.escape(block.old), s["note"]))
        else:
            rendered = render(block)
            if rendered is not None:
                story.append(rendered)
    return story
