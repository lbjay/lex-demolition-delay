"""Build and check synthetic motion and redline documents in a new directory."""

import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from reportlab.platypus import Paragraph

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from chapter import Block
from chapter_layout import redline_paragraph
from combined_motion import parse, story, styles, write_pair
from docx_story import W_NS

HEADING = "RENDERING TEST / FICTIONAL EXAMPLE"
LABEL = "Test fixture · working draft · December 15, 2026"
RED = "B00020"
W = f"{{{W_NS}}}"
FILES = {"motion.docx", "motion.pdf", "redline.docx", "redline.pdf"}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def normalize(text):
    return " ".join(text.split())


def render(directory):
    # Exercise the existing Markdown parser and both kinds of amendment markup.
    source = HERE / "fixtures" / "motion.md"
    opening, steps = parse(source)
    first, second = steps
    substep, = first.paragraphs("alpha")
    replacement, = second.paragraphs()
    match = re.fullmatch(r'Strike “(.+?)” and insert “(.+?)”\.', substep)
    check(match, "Unexpected fixture substitution")
    old, new = match.groups()
    s = styles()
    motion = story(opening, steps, s, HEADING, "Example club meeting rules")
    redline = [
        Paragraph(HEADING, s["kicker"]),
        Paragraph("Example redline", s["title"]),
        redline_paragraph(Block("1", "step", "§ 1.", f"Meet on {old} at noon.",
                                f"Meet on {new} at noon.", new_label="§ 1."), s),
        redline_paragraph(Block("2", "step", "§ 2.", "Reply promptly.", None), s),
        redline_paragraph(Block("3", "step", "", None, replacement), s),
    ]
    directory.mkdir()
    write_pair(directory / "motion", "Example motion", motion, LABEL)
    write_pair(directory / "redline", "Example redline", redline, LABEL)


def validate(directory):
    check({p.name for p in directory.iterdir()} == FILES, "Unexpected trial file list")
    for path in directory.iterdir():
        check(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
              "Expected regular, unshared fixture files")
    for name in ("motion", "redline"):
        with ZipFile(directory / f"{name}.docx") as archive:
            check(archive.testzip() is None, "Damaged DOCX")
            doc = ET.fromstring(archive.read("word/document.xml"))
            footer = ET.fromstring(archive.read("word/footer1.xml"))
        check(LABEL in "".join(footer.itertext()), "Missing DOCX draft label")
        paragraphs = [normalize("".join(p.itertext())) for p in doc.iter(W + "p")]
        if name == "motion":
            source = (HERE / "fixtures" / "motion.md").read_text()
            expected = [line.strip().removeprefix("> ").replace("**", "")
                        for line in source.splitlines() if line.strip()]
            check(paragraphs[3:] == expected, "Motion differs from Markdown")
        else:
            check(paragraphs == [
                HEADING, "Example redline", "§ 1. Meet on Monday Friday at noon.",
                "§ 2. Reply promptly.", "§ 2. Notice — Give members [notice period] to reply.",
            ], "Redline content changed")
            deleted, added = [], []
            for run in doc.iter(W + "r"):
                color = run.find(f"{W}rPr/{W}color")
                struck = run.find(f"{W}rPr/{W}strike") is not None
                shading = run.find(f"{W}rPr/{W}shd")
                check((color is not None and color.get(W + "val") == RED) == struck,
                      "Incorrect DOCX deletion color")
                if struck:
                    deleted.append("".join(run.itertext()))
                if shading is not None:
                    check(color is None and shading.get(W + "fill") == "FFF2A8",
                          "Incorrect DOCX addition colors")
                    added.append("".join(run.itertext()))
            check("".join(deleted) == "Monday§ 2. Reply promptly.", "Incorrect DOCX deletions")
            check("".join(added) == "Friday§ 2. Notice — Give members [notice period] to reply.",
                  "Incorrect DOCX additions")
        pdf = directory / f"{name}.pdf"
        text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], encoding="utf-8")
        check(normalize(text) == normalize(" ".join([*paragraphs, LABEL, "Page 1"])),
              f"{name} PDF and DOCX differ")
        check(text.count("\f") == 1, "Expected a single fixture page")
        if name == "redline":
            page = ET.fromstring(subprocess.check_output(
                ["pdftohtml", "-xml", "-stdout", str(pdf)]))
            red_fonts = {font.get("id") for font in page.iter("fontspec")
                         if font.get("color", "").upper() == "#" + RED}
            red_text = " ".join("".join(t.itertext()) for t in page.iter("text")
                                if t.get("font") in red_fonts)
            check(normalize(red_text) == "Monday § 2. Reply promptly.",
                  "Incorrect PDF redline coloring")
            pixels = subprocess.check_output(["pdftoppm", "-r", "72", str(pdf)])
            check(bytes.fromhex("FFF2A8") in pixels, "Missing yellow PDF highlight")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    render(target)
    validate(target)
    print("Validated synthetic motion and redline in PDF and DOCX.")
