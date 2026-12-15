"""Generate the complete site into a new directory, once validation succeeds."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import documents
import validate
import website

ROOT = Path(__file__).resolve().parents[1]


def build(output):
    if output.is_symlink() or (output.exists() and output != ROOT / "dist"):
        raise FileExistsError("Choose a new output directory for a custom build")
    if output.exists():
        validate.files(output)
    revisions = {k: date.fromisoformat(v) for k, v in
                 json.loads((ROOT / "content/revisions.json").read_text()).items()}
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "site"
        docs = stage / "documents"
        docs.mkdir(parents=True)
        summary, blocks = documents.generate(ROOT, docs, revisions["draft"], revisions["article"])
        website.page(ROOT, stage, summary, revisions)
        validate.files(stage)
        validate.documents(ROOT, docs, blocks)
        if output.exists():
            # Update only previously validated generated files, with the page last.
            for name in sorted(validate.EXPECTED, key=lambda path: path == "index.html"):
                (stage / name).replace(output / name)
        else:
            stage.rename(output)
    print(f"Verified {len(validate.EXPECTED)} files in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    build(parser.parse_args().output)
