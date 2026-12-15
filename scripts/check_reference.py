"""Check an explicitly supplied official PDF against the public transcription."""

import hashlib
import re
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chapter import load_baseline


def normalize(text):
    text = text.replace("“", '"').replace("”", '"').replace("’", "'")
    text = re.sub(r"\s*\[", " [", text)
    return re.sub(r"\s+", " ", text).strip()


def ecode_body(pdf):
    """Return the eCode text from the HISTORY note on, without page furniture or editor's notes."""
    raw = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True
    ).stdout
    raw = raw[raw.index("[HISTORY:"):]
    kept, in_note = [], False
    for line in raw.splitlines():
        s = line.strip()
        if re.match(r"^\d+\.\s+Editor's Note", s):
            in_note = True
        if in_note:
            in_note = bool(s)
            continue
        if s in ("Town of Lexington, MA",) or s.startswith("Downloaded from https://ecode360.com"):
            continue
        if re.fullmatch(r"§ 19-\d+\s+(BUILDINGS, DEMOLITION OF|LEXINGTON CODE)\s+§ 19-\d+", s):
            continue
        kept.append(s)
    body = normalize(" ".join(kept))
    # Footnote reference numbers print as trailing digits on article numbers.
    return body.replace("Art. 301;", "Art. 30;").replace("Art. 152;", "Art. 15;")


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "references"
    source = json.loads((folder / "source.json").read_text())
    pdf = Path(sys.argv[1])
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != source["pdf_sha256"]:
        sys.exit("Official PDF digest differs")
    blocks = load_baseline(folder)
    if normalize(" ".join(b.reading(False) for b in blocks)) != ecode_body(pdf):
        sys.exit("Transcription differs from the official PDF")
    print(f"Verified {len(blocks)} ordered blocks against the PDF.")
