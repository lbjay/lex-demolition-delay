"""Reject unexpected files and check the built site before packaging."""

import re
import subprocess
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

from website import CHARTS, FORMAL, chart_source

PDFS = {*FORMAL, *CHARTS, "summary"}
EXPECTED = {"index.html", "style.css", *(v[0] for v in CHARTS.values()),
            *(f"documents/{s}.pdf" for s in PDFS),
            *(f"documents/{s}.docx" for s in FORMAL)}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def public_text(text):
    check(not re.search(r"(?:https?|file):|/(home|Users|tmp)/|[A-Za-z]:\\|localhost|127\.0\.0\.1|"
                        r"\.\.[/\\]|\[\[|\]\(|\S+@\S+\.\w+", text, re.I),
          "Unexpected private reference or unrendered link")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.ids = set()
        self.targets = set()

    def handle_comment(self, comment):
        raise ValueError("Unexpected HTML comment")

    def handle_starttag(self, tag, attrs):
        check(tag in ("html head meta title link body header svg path nav main h1 h2 h3 p br "
                      "time section a img ul li b span div blockquote table thead tbody tr th td").split(),
              "Unexpected HTML element")
        for name, value in attrs:
            check(name in ("href src lang charset content rel name datetime width height alt "
                           "aria-label aria-hidden id class viewbox d scope").split(),
                  "Unexpected HTML attribute")
            if name == "id":
                check(value and value not in self.ids, "Empty or duplicate section ID")
                self.ids.add(value)
            elif name == "href" and tag == "a" and value and value.startswith("#"):
                self.targets.add(value[1:])
            elif name in {"href", "src"}:
                self.links.add(value)


def files(out):
    paths = set()
    for p in out.rglob("*"):
        check(not p.is_symlink(), "Unexpected symbolic link")
        if p == out / "documents" and p.is_dir():
            continue
        check(p.is_file() and p.stat().st_nlink == 1 and p.stat().st_size,
              "Unexpected directory, shared file or empty file")
        paths.add(p.relative_to(out).as_posix())
    check(paths == EXPECTED, "Site file list differs from the 13 approved paths")
    page = Page()
    source = (out / "index.html").read_text()
    public_text(source)
    page.feed(source)
    page.close()
    check(page.targets <= page.ids, "Broken section link")
    # Keep the article DOCX at its original URL. Older builds also link to it.
    allowed = EXPECTED - {"index.html"}
    check(allowed - {"documents/article.docx"} <= page.links <= allowed,
          "Unexpected or missing site link")
    css = (out / "style.css").read_text()
    public_text(css)
    check(not re.search(r"url\s*\(|@import|/\*", css, re.I), "Unexpected CSS reference")
    images(out)


def images(out, slugs=CHARTS):
    for slug in slugs:
        filename = CHARTS[slug][0]
        with Image.open(out / filename) as image:
            check(image.format == ("JPEG" if filename.endswith(".jpg") else "PNG"),
                  "Image format mismatch")
            check(not image.getexif() and not image.info.keys() & {"comment", "xmp", "icc_profile"}
                  and not getattr(image, "text", {}), "Unexpected image metadata")
            image.load()


def compact(text):
    return re.sub(r"\s+", "", text.replace("**", ""))


def pdf_text(path):
    def read(*cmd):
        return subprocess.check_output([*cmd, str(path)], encoding="utf-8")
    info = read("pdfinfo")
    public_text(info)
    check(not re.search(r"^JavaScript:\s+yes", info, re.M), "Unexpected PDF script")
    check(not read("pdfinfo", "-meta").strip(), "Unexpected PDF metadata stream")
    check(len(read("pdfinfo", "-url").strip().splitlines()) <= 1, "Unexpected PDF URL")
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], encoding="utf-8")
    public_text(text)
    return text


def word_paragraphs(path):
    with ZipFile(path) as archive:
        entries = {"[Content_Types].xml", "_rels/.rels", "docProps/core.xml",
                   "word/document.xml", "word/_rels/document.xml.rels", "word/footer1.xml"}
        check(set(archive.namelist()) == entries and len(archive.namelist()) == len(entries),
              "Unexpected Word package entries")
        for entry in entries:
            root = ET.fromstring(archive.read(entry))
            public_text(" ".join(root.itertext()))
            if entry == "docProps/core.xml":
                check(all(tag.tag.split("}")[-1] in {"title", "created"} for tag in root),
                      "Unexpected document properties")
            if entry.endswith(".rels"):
                for rel in root:
                    check(rel.get("Target") in {"word/document.xml", "docProps/core.xml", "footer1.xml"}
                          and rel.get("TargetMode") is None, "Unexpected Word relationship")
        return ET.fromstring(archive.read("word/document.xml")).findall(".//" + W + "p")


def projection(paragraph, amended):
    parts = []
    for run in paragraph.iter(W + "r"):
        props = run.find(W + "rPr")
        struck = props.find(W + "strike") is not None
        underline = props.find(W + "u")
        added = underline is not None
        check(all(props.find(W + tag) is None for tag in ("color", "shd", "highlight")),
              "Unexpected redline color or highlighting")
        check(not added or (not struck and underline.get(W + "val") == "single"),
              "Expected single underlining only on additions")
        if not (struck if amended else added):
            parts.append("".join(run.itertext()))
    return "".join(parts)


def documents(root, out, blocks, revision, *, slugs=PDFS):
    for slug in slugs:
        text = pdf_text(out / f"{slug}.pdf")
        if slug in CHARTS:
            title, subtitle, diagram, rows, note = chart_source(root / f"citizen-petition/{slug}.md")
            check(text.count("\f") == 1 and compact(title) in compact(text), "Invalid chart PDF")
            # Read in drawing order so adjacent columns do not interrupt a label.
            raw = compact(subprocess.check_output(
                ["pdftotext", "-raw", str(out / f"{slug}.pdf"), "-"], encoding="utf-8"))
            labels = re.findall(r'(?:\[|\{\{)\(?"([^"]+)"|-->\|([^|]+)\|', diagram)
            check(labels and compact(subtitle or "") in raw and all(
                compact(re.sub(r"<[^>]+>", " ", node or edge)) in raw for node, edge in labels
            ), f"Missing PDF chart label in {slug}")
            check(all(compact(cell) in raw for row in [*rows, [note or ""]] for cell in row),
                  f"Missing PDF comparison text in {slug}")
            continue
        dated = slug in {"motion", "redline"}
        suffix = "" if dated else r" · \d{4}-\d\d-\d\d"
        body = re.sub(rf"(?m)^.*· working draft{suffix}\s+Page \d+\s*$", "", text).strip()
        if slug in FORMAL:
            paras = word_paragraphs(out / f"{slug}.docx")
            word = ["".join(p.itertext()) for p in paras]
            check(compact(body) == compact(" ".join(word)), f"PDF/DOCX mismatch in {slug}")
            if dated:
                date = f"({revision.month}/{revision.day}/{revision.year})"
                check(word[-1] == date and body.endswith(date) and body.count(date) == 1,
                      f"Expected a single final revision date in {slug}")
                paras = paras[:-1]
                body = body.removesuffix(date)
            if slug == "redline":
                for p, block in zip(paras[5:], blocks, strict=True):
                    for amended in (False, True):
                        check(compact(projection(p, amended)) == compact(block.reading(amended)),
                              f"Redline reconstruction failed at {block.key}")
            if slug == "amended-bylaw":
                expected = [b.reading(True) for b in blocks if b.new is not None]
                check(list(map(compact, word[5:])) == list(map(compact, expected)),
                      "Amended document differs from motion application")
        if slug in {"article", "motion", "summary"}:
            name = "warrant-article" if slug == "article" else slug
            source = (root / f"citizen-petition/{name}.md").read_text()
            plain = re.sub(r"(?m)^(?:##? |>\s?)", "", source)
            check(compact(body).endswith(compact(plain)), f"Text differs from {name} Markdown")
