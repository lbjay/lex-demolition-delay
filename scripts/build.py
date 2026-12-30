"""Build the complete site or preview one validated download locally."""
import argparse
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import documents
import validate
import website

ROOT = Path(__file__).resolve().parents[1]


def revisions_for(root):
    return {k: date.fromisoformat(v) for k, v in
            json.loads((root / "citizen-petition/revisions.json").read_text()).items()}


def preview_slug(name):
    # Match the whole item name first, including names like amended-bylaw.
    for slug in sorted(validate.PDFS, key=len, reverse=True):
        if name == slug or re.fullmatch(rf"{re.escape(slug)}-[\w.-]+", name):
            return slug
    raise ValueError("Expected a preview item with an optional tag, e.g. redline-v3. "
                     "Use letters, digits, underscores, periods or hyphens in the tag.")


def preview(root, name):
    slug = preview_slug(name)
    output = root / "citizen-petition" / "preview"
    if output.is_symlink():
        raise ValueError("Expected a local preview directory")
    revisions = revisions_for(root)
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output, prefix=".tmp") as temp:
        stage = Path(temp)
        docs = stage / "documents"
        docs.mkdir()
        files = [docs / f"{slug}.pdf"]
        if slug in website.CHARTS:
            website.charts(root, stage, revisions["draft"].isoformat(), slugs=[slug])
            validate.images(stage, [slug])
            files.append(stage / website.CHARTS[slug][0])
            blocks = None
        else:
            _, blocks = documents.generate(root, docs, revisions["draft"], revisions["article"],
                                           only=slug)
            if slug in website.FORMAL:
                files.append(docs / f"{slug}.docx")
        validate.documents(root, docs, blocks, revisions["draft"], slugs=[slug])
        destinations = []
        for path in files:
            destinations.append(path.replace(output / f"{name}{path.suffix}"))
        for destination in destinations:
            print(destination)


def build(output):
    if output.is_symlink() or (output.exists() and output != ROOT / "dist"):
        raise FileExistsError("Choose a new output directory for a custom build")
    if output.exists():
        validate.files(output)
    revisions = revisions_for(ROOT)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "site"
        docs = stage / "documents"
        docs.mkdir(parents=True)
        summary, blocks = documents.generate(ROOT, docs, revisions["draft"], revisions["article"])
        website.charts(ROOT, stage, revisions["draft"].isoformat())
        (stage / "index.html").write_text(website.page(ROOT, stage, summary, revisions))
        shutil.copyfile(ROOT / "assets/style.css", stage / "style.css")
        validate.files(stage)
        validate.documents(ROOT, docs, blocks, revisions["draft"])
        if output.exists():
            # Update only previously validated generated files, with the page last.
            for name in sorted(validate.EXPECTED, key=lambda path: path == "index.html"):
                (stage / name).replace(output / name)
        else:
            stage.rename(output)
    print(f"Verified {len(validate.EXPECTED)} files in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, default=ROOT / "dist")
    mode.add_argument("--only", metavar="ITEM[-TAG]",
                      help="write one item to citizen-petition/preview/ (e.g. redline-v3). "
                           "Items: " + ", ".join(sorted(validate.PDFS)))
    args = parser.parse_args()
    if args.only is not None:
        try:
            preview(ROOT, args.only)
        except ValueError as error:
            parser.error(str(error))
    else:
        build(args.output)
