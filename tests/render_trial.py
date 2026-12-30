"""Build and check synthetic motion and redline documents in a new directory."""

import re
import subprocess
import sys
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image
from reportlab.platypus import Paragraph

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from chapter import Block
from chapter_layout import redline_paragraph
from combined_motion import parse, story, styles
from documents import write_dated_pair
from docx_story import W_NS

HEADING = "RENDERING TEST / FICTIONAL EXAMPLE"
REVISION = date(2027, 1, 3)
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
    write_dated_pair(directory / "motion", "Example motion", motion, REVISION)
    write_dated_pair(directory / "redline", "Example redline", redline, REVISION)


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
        label = f"Example {name} · working draft"
        check("".join(footer.itertext()).startswith(label + "Page "), "Incorrect DOCX draft label")
        last = list(doc.iter(W + "p"))[-1]
        check("".join(last.itertext()) == "(1/3/2027)" and last.find(f".//{W}b") is not None,
              "Expected a bold revision date at the end")
        paragraphs = [normalize("".join(p.itertext())) for p in doc.iter(W + "p")]
        if name == "motion":
            source = (HERE / "fixtures" / "motion.md").read_text()
            expected = [line.strip().removeprefix("> ").replace("**", "")
                        for line in source.splitlines() if line.strip()]
            check(paragraphs[3:-1] == expected, "Motion differs from Markdown")
        else:
            check(paragraphs[:-1] == [
                HEADING, "Example redline", "§ 1. Meet on Monday Friday at noon.",
                "§ 2. Reply promptly.", "§ 2. Notice — Give members [notice period] to reply.",
            ], "Redline content changed")
            deleted, added = [], []
            for run in doc.iter(W + "r"):
                props = run.find(W + "rPr")
                check(all(props.find(W + tag) is None for tag in ("color", "shd", "highlight")),
                      "Unexpected DOCX redline color or highlighting")
                if props.find(W + "strike") is not None:
                    deleted.append("".join(run.itertext()))
                underline = props.find(W + "u")
                if underline is not None:
                    check(underline.get(W + "val") == "single", "Expected a single underline")
                    added.append("".join(run.itertext()))
            check("".join(deleted) == "Monday§ 2. Reply promptly.", "Incorrect DOCX deletions")
            check("".join(added) == "Friday§ 2. Notice — Give members [notice period] to reply.",
                  "Incorrect DOCX additions")
        pdf = directory / f"{name}.pdf"
        text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], encoding="utf-8")
        check(normalize(text) == normalize(" ".join([*paragraphs, label, "Page 1"])),
              f"{name} PDF and DOCX differ")
        check(text.count("\f") == 1, "Expected a single fixture page")
        if name == "redline":
            check_pdf_marks(pdf)


def check_pdf_marks(pdf):
    """Locate the horizontal lines relative to the words in the rendered fixture."""
    boxes = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox", str(pdf), "-"]))
    image = Image.open(BytesIO(subprocess.check_output(["pdftoppm", "-r", "216", str(pdf)])))
    red, green, blue = image.split()
    check(red == green == blue, "Unexpected PDF redline color")
    for word, low, high in (("Monday", .3, .7), ("Friday", .8, 1.1)):
        box = next(w for w in boxes.findall(".//{*}word") if w.text == word)
        x1, y1, x2, y2 = (round(3 * float(box.get(k))) for k in ("xMin", "yMin", "xMax", "yMax"))
        rows = [y for y in range(y1, y2 + 3)
                if all(image.getpixel((x, y))[0] < 128 for x in range(x1 + 2, x2 - 2))]
        check(rows and all(low <= (y - y1) / (y2 - y1) <= high for y in rows),
              f"Missing or misplaced PDF marking on {word}")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    render(target)
    validate(target)
    print("Validated synthetic motion and redline in PDF and DOCX.")
