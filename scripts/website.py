"""Build the single-page website and one-page diagram downloads."""

import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory

from PIL import Image

from combined_motion import markup

CHARTS = {
    "flowchart": ("flowchart.jpg", "One-page process flow chart",
                  "Open the proposed demolition review process from application to permit issuance"),
    "inventory-flowchart": ("inventory-flowchart.png", "Significant building flow chart",
                            "Open the National Register and Inventory criteria for a significant building"),
}
FORMAL = {
    "article": "Warrant article", "motion": "Motion",
    "redline": "Chapter 19 with changes marked", "amended-bylaw": "Chapter 19 as amended",
}


def chart_source(path):
    source = path.read_text().strip()
    match = re.fullmatch(r"# ([^\n]+)\n\n(?:\*\*([^\n]+)\*\*\n\n)?"
                         r"\x60{3}mermaid\n(.+?)\n\x60{3}", source, re.S)
    if not match or re.search(r"https?:|file:|javascript:|\x60|^\s*click\b", match[3], re.I | re.M):
        raise ValueError(f"Expected a local Mermaid diagram in {path.name}")
    return match.groups()


def template(root, name):
    return Template((root / "templates" / name).read_text().strip())


def charts(root, out, revision, *, slugs=CHARTS):
    sources = {slug: chart_source(root / "citizen-petition" / f"{slug}.md") for slug in slugs}
    sections = []
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for slug, (title, subtitle, diagram) in sources.items():
            data = dict(title=title, subtitle=subtitle, diagram=diagram, revision=revision)
            (work / f"{slug}.json").write_text(json.dumps(data))
        env = dict(os.environ, PUPPETEER_CACHE_DIR=str(root / "node_modules/.cache/puppeteer"))
        subprocess.run(["node", "scripts/charts.mjs", temp, *sources], cwd=root,
                       check=True, env=env, timeout=120)
        for slug, (title, subtitle, _) in sources.items():
            filename, caption, alt = CHARTS[slug]
            with Image.open(work / f"{slug}.png") as source:
                image = source.convert("RGB")
                if min(image.size) < 800 or image.getextrema()[0][0] > 200:
                    raise ValueError(f"Empty or undersized chart: {slug}")
                image.save(out / filename, quality=95, optimize=True)
            shutil.copyfile(work / f"{slug}.pdf", out / "documents" / f"{slug}.pdf")
            sections.append(template(root, "chart.html").substitute(
                title=html.escape(title), slug=slug, image=filename, width=image.width,
                height=image.height, alt=alt, caption=caption))
    return "\n    ".join(sections)


def page(root, out, summary, revisions):
    title, parts = summary
    suffix = ": Summary of Changes"
    if not title.endswith(suffix):
        raise ValueError("Expected summary title and subtitle")
    sections = []
    for kind, text in parts[1:]:
        tag = "h3" if kind == "heading" else "p"
        sections.append(f"<{tag}>{markup(text)}</{tag}>")
    downloads = []
    for slug, label in FORMAL.items():
        links = f'<a href="documents/{slug}.pdf">{label} (PDF)</a>'
        links += f' · <a href="documents/{slug}.docx" aria-label="{label} (DOCX)">DOCX</a>'
        if slug == "article":
            links += f' · revised <time datetime="{revisions["article"]}">{revisions["article"]:%B %d, %Y}</time>'
        downloads.append(f"<li>{links}</li>")
    draft = revisions["draft"]
    content = template(root, "index.html").substitute(
        title=html.escape(title.removesuffix(suffix)), draft_iso=draft.isoformat(),
        draft=draft.strftime("%B %d, %Y"), intro=markup(parts[0][1]),
        sections="\n      ".join(sections), charts=charts(root, out, draft.isoformat()),
        downloads="\n        ".join(downloads))
    (out / "index.html").write_text(content + "\n")
    shutil.copyfile(root / "assets/style.css", out / "style.css")
