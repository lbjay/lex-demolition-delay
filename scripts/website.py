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

from combined_motion import markup, parse
from documents import parse_prose

CHARTS = {
    "flowchart": ("flowchart.jpg", "Proposed demolition review and comparison",
                  "Open the proposed demolition review process and comparison with current rules"),
}
FORMAL = {
    "article": "Warrant article", "motion": "Motion",
    "redline": "Chapter 19 with changes marked", "amended-bylaw": "Chapter 19 as amended",
}


def chart_source(path):
    source = path.read_text().strip()
    match = re.fullmatch(r"# ([^\n]+)\n\n(?:\*\*([^\n]+)\*\*\n\n)?"
                         r"\x60{3}mermaid\n(.+?)\n\x60{3}(?:\n\n(\|.+\|)(?:\n\n([^|\n]+))?)?", source, re.S)
    if not match or re.search(r"https?:|file:|javascript:|\x60|^\s*click\b", match[3], re.I | re.M):
        raise ValueError(f"Expected a local Mermaid diagram in {path.name}")
    title, subtitle, diagram, table, note = match.groups()
    rows = []
    if table:
        for line in table.splitlines():
            cells = [cell.strip() for cell in line[1:-1].split("|")]
            if not line.endswith("|") or not line.startswith("|") or len(cells) != 3 or not all(cells):
                raise ValueError(f"Expected three comparison columns in {path.name}")
            rows.append(cells)
        if len(rows) != 5 or rows.pop(1) != ["---"] * 3:
            raise ValueError(f"Expected a header and three comparison rows in {path.name}")
    return title, subtitle, diagram, rows, note


def comparison(rows, note=None):
    if not rows:
        return ""
    header = "".join(f'<th scope="col">{html.escape(cell)}</th>' for cell in rows[0])
    body = "".join(
        f'<tr><th scope="row">{html.escape(label)}</th>'
        + "".join(f"<td>{html.escape(cell)}</td>" for cell in cells) + "</tr>"
        for label, *cells in rows[1:])
    table = f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"
    return table + (f'<p class="note">{html.escape(note)}</p>' if note else "")


def template(root, name):
    return Template((root / "templates" / name).read_text().strip())


def charts(root, out, revision, *, slugs=CHARTS):
    sources = {slug: chart_source(root / "citizen-petition" / f"{slug}.md") for slug in slugs}
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for slug, (title, subtitle, diagram, rows, note) in sources.items():
            data = dict(title=title, subtitle=subtitle, diagram=diagram, revision=revision,
                        comparison=comparison(rows, note))
            (work / f"{slug}.json").write_text(json.dumps(data))
        env = dict(os.environ, PUPPETEER_CACHE_DIR=str(root / "node_modules/.cache/puppeteer"))
        subprocess.run(["node", "scripts/charts.mjs", temp, *sources], cwd=root,
                       check=True, env=env, timeout=120)
        for slug in sources:
            filename = CHARTS[slug][0]
            with Image.open(work / f"{slug}.png") as source:
                image = source.convert("RGB")
                if min(image.size) < 800 or image.getextrema()[0][0] > 200:
                    raise ValueError(f"Empty or undersized chart: {slug}")
                image.save(out / filename, quality=95, optimize=True)
            shutil.copyfile(work / f"{slug}.pdf", out / "documents" / f"{slug}.pdf")


def chart_sections(root, out):
    sections = []
    for slug, (filename, caption, alt) in CHARTS.items():
        title, subtitle, _, rows, note = chart_source(root / "citizen-petition" / f"{slug}.md")
        with Image.open(out / filename) as image:
            sections.append(template(root, "chart.html").substitute(
                title=html.escape(title), subtitle=html.escape(subtitle or ""),
                slug=slug, image=filename, width=image.width, comparison=comparison(rows, note),
                height=image.height, alt=alt, caption=caption))
    return "\n      ".join(sections)


def motion_text(path):
    opening, steps = parse(path)
    paragraphs = [f"<p>{markup(opening)}</p>"]
    for number, step in enumerate(steps, 1):
        paragraphs.append(f'<p class="step">{number}. {markup(step.text)}</p>')
        letter = ord("a")
        for kind, text in step.body:
            if kind == "alpha":
                paragraphs.append(f'<p class="substep">{chr(letter)}. {markup(text)}</p>')
                letter += 1
            else:
                paragraphs.append(f"<blockquote>{markup(text)}</blockquote>")
    return "\n      ".join(paragraphs)


def downloads():
    labels = {**FORMAL, "summary": "Summary of Changes",
              **{slug: chart[1] for slug, chart in CHARTS.items()}}
    for slug, label in labels.items():
        formats = ["PDF"]
        if slug in FORMAL and slug != "article":
            formats.append("DOCX")
        links = [f'<a href="documents/{slug}.{fmt.lower()}" aria-label="{label} ({fmt})">{fmt}</a>'
                 for fmt in formats]
        yield f'<li><span>{label}</span>{" ".join(links)}</li>'


def page(root, out, summary, revisions):
    """Render HTML using the already built images for their intrinsic sizes."""
    content = root / "citizen-petition"
    article_title, article = parse_prose(content / "warrant-article.md")
    title, parts = summary
    suffix = ": Summary of Changes"
    if not title.endswith(suffix):
        raise ValueError("Expected summary title and subtitle")
    sections = []
    for kind, text in parts[1:]:
        tag = "h3" if kind == "heading" else "p"
        sections.append(f"<{tag}>{markup(text)}</{tag}>")
    draft = revisions["draft"]
    return template(root, "index.html").substitute(
        title=html.escape(title.removesuffix(suffix)), draft_iso=draft.isoformat(),
        draft=draft.strftime("%B %d, %Y"), intro=markup(parts[0][1]),
        article_iso=revisions["article"], article_date=revisions["article"].strftime("%B %d, %Y"),
        article_title=html.escape(article_title),
        article="\n      ".join(f"<p>{markup(text)}</p>" for _, text in article),
        motion=motion_text(content / "motion.md"), sections="\n      ".join(sections),
        charts=chart_sections(root, out), downloads="\n        ".join(downloads())) + "\n"
