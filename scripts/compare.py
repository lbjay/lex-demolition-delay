"""Summarize how a change alters the sources and generated site compared with a base build.

Writes a Markdown report for the job summary and prints a GitHub warning when a content
change has no matching revision date in citizen-petition/revisions.json.
"""
import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate

DIFF_LIMIT = 300  # lines per document, to keep the job summary readable


def pdf_lines(path):
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], encoding="utf-8")
    return [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]


def word_body(path):
    with ZipFile(path) as archive:  # core.xml holds only the creation time
        return archive.read("word/document.xml") + archive.read("word/footer1.xml")


# Chart rendering is not byte-for-byte repeatable, so images follow their sources.
IMAGES = {"flowchart.jpg": "citizen-petition/flowchart.md"}


def same(name, a, b, sources):
    if name in IMAGES:
        return IMAGES[name] not in sources
    if name.endswith(".pdf"):
        return pdf_lines(a) == pdf_lines(b)
    if name.endswith(".docx"):
        return word_body(a) == word_body(b)
    return a.read_bytes() == b.read_bytes()


def petition_dir(root):
    # A pull request can still have a base revision from before the rename.
    folder = root / "citizen-petition"
    return folder if folder.is_dir() else root / "content"


def source_files(root):
    return {f"{name}/{p.name}": p.read_bytes()
            for name, folder in (("citizen-petition", petition_dir(root)), ("references", root / "references"))
            for p in folder.glob("*") if p.is_file()}


def changed_sources(base, head):
    before, after = source_files(base), source_files(head)
    return sorted(n for n in before.keys() | after.keys() if before.get(n) != after.get(n))


def date_warnings(base, head, sources):
    dates = [json.loads((petition_dir(root) / "revisions.json").read_text()) for root in (base, head)]
    warnings = []
    if "citizen-petition/warrant-article.md" in sources and dates[0]["article"] == dates[1]["article"]:
        warnings.append("The warrant article changed but its date in citizen-petition/revisions.json did not.")
    others = [n for n in sources if n.startswith("citizen-petition/")
              and n not in ("citizen-petition/warrant-article.md", "citizen-petition/revisions.json")]
    if others and dates[0]["draft"] == dates[1]["draft"]:
        warnings.append(f"{', '.join(others)} changed but the draft date in citizen-petition/revisions.json did not.")
    return warnings


def report(base, base_site, head, head_site):
    sources = changed_sources(base, head)
    out = ["## Changes compared with the base branch", ""]
    out += ["Changed sources: " + (", ".join(f"`{n}`" for n in sources) or "none"), ""]
    warnings = date_warnings(base, head, sources)
    out += [f"> [!WARNING]\n> {w}\n" for w in warnings]
    out += ["| Generated file | Status |", "| --- | --- |"]
    changed = []
    for name in sorted(validate.EXPECTED):
        a, b = base_site / name, head_site / name
        status = "added" if not a.exists() else "unchanged" if same(name, a, b, sources) else "changed"
        if status != "unchanged" and name.endswith(".pdf"):
            changed.append(name)
        out.append(f"| `{name}` | {status} |")
    built = {p.relative_to(base_site).as_posix() for p in base_site.rglob("*") if p.is_file()}
    out += [f"| `{name}` | removed |" for name in sorted(built - validate.EXPECTED)]
    out.append("")
    out += ["PDFs are compared by text, Word files by document body and chart images by "
            "their Markdown source.", ""]
    for name in changed:
        old = pdf_lines(base_site / name) if (base_site / name).exists() else []
        diff = list(difflib.unified_diff(old, pdf_lines(head_site / name), lineterm="", n=1))[2:]
        more = len(diff) - DIFF_LIMIT
        body = "\n".join(diff[:DIFF_LIMIT]).replace("```", "`​``")
        out += [f"<details><summary>Text changes in <code>{name}</code></summary>", "",
                "```diff", body, "```", "", f"{more} more lines not shown." if more > 0 else "",
                "</details>", ""]
    return "\n".join(out), warnings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "base_site", "head", "head_site"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--summary", type=Path, required=True, help="Markdown file to append to")
    args = parser.parse_args()
    text, warnings = report(args.base, args.base_site, args.head, args.head_site)
    with args.summary.open("a", encoding="utf-8") as summary:
        summary.write(text + "\n")
    for warning in warnings:
        print(f"::warning title=Revision date::{warning}")
