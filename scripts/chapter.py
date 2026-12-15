"""Apply the numbered motion once and retain both readings of each provision."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Block:
    key: str
    kind: str
    label: str
    old: str | None
    new: str | None
    history: str = ""
    new_label: str = ""

    def reading(self, amended):
        text = self.new if amended else self.old
        if text is None:
            return ""
        label = self.new_label if amended else self.label
        if self.kind == "def":
            label += " —"
        return " ".join(part for part in (label, text, self.history) if part)


def load_baseline(folder: Path):
    provenance = json.loads((folder / "source.json").read_text())
    data = (folder / "chapter-19.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != provenance["text_sha256"]:
        raise ValueError("Verify the changed Chapter 19 transcription against the official PDF")
    blocks = [Block(b["key"], b["kind"], b["label"], b["text"], b["text"],
                    b["history"], b["label"]) for b in json.loads(data)]
    if not blocks or len(set(b.key for b in blocks)) != len(blocks):
        raise ValueError("Missing chapter or duplicate provision")
    return blocks


# Targets and operation types are reviewed here. Replacement prose comes from Markdown.
TARGETS = (
    "In § 19-2, strike the definition of DEMOLITION and insert the following.",
    "In § 19-2, amend the definition of SIGNIFICANT BUILDING as follows.",
    "In § 19-2, insert the following definitions in alphabetical order.",
    "In § 19-3, strike Subsection A and insert the following.",
    "In § 19-3, make the following substitutions.",
    "At the end of § 19-3D, insert the following.",
    "Strike § 19-3F(3) and insert the following.",
    "After § 19-3F, insert the following subsection.",
    "Strike § 19-8 in its entirety and insert the following.",
    "After § 19-8, insert the following section.",
)


def extract(pattern, text):
    match = re.fullmatch(pattern, text)
    if not match:
        raise ValueError("Unexpected motion wording or label. Review amendment mapping.")
    return match.groups()


def substitute(block, old, new=""):
    if block.old.count(old) != 1 or block.new != block.old:
        raise ValueError(f"Expected exactly one unchanged target in {block.key}")
    block.new = block.old.replace(old, new)


def amend(chapter, steps):
    """Modify a fresh baseline in place. Reject missing, extra or reordered operations."""
    if tuple(step.text for step in steps) != TARGETS:
        raise ValueError("Motion targets changed. Review the numbered instructions.")
    blocks = {b.key: b for b in chapter}

    def insert(after, key, kind, label, text):
        if key in blocks:
            raise ValueError(f"Duplicate insertion at {key}")
        block = Block(key, kind, "", None, text, new_label=label)
        chapter.insert(chapter.index(blocks[after]) + 1, block)
        blocks[key] = block
        return key

    def body(n):
        return steps[n-1].paragraphs("alpha" if n in (2, 5) else "quote")

    demolition, = body(1)
    blocks["19-2/DEMOLITION"].new, = extract(r"\*\*DEMOLITION\*\* — (.+)", demolition)

    a, b, c = body(2)
    substitute(blocks["19-2/SB/A"], *extract(r"In paragraph A, strike “([^”]+)”\.", a))
    substitute(blocks["19-2/SB/B"], *extract(
        r"In paragraph B, strike “([^”]+)” and insert “([^”]+)”", b))
    extract(r"Strike paragraph C in its entirety\.", c)
    blocks["19-2/SB/C"].new = None

    definitions = [
        ("19-2/DEMOLITION BY NEGLECT", "DEMOLITION PERMIT"),
        ("19-2/SB/C", "STATE INVENTORY"),
        ("19-2/STATE INVENTORY", "SUBSTANTIAL PARTIAL DEMOLITION"),
    ]
    for (after, term), paragraph in zip(definitions, body(3), strict=True):
        text, = extract(r"\*\*" + term + r"\*\* — (.+)", paragraph)
        insert(after, "19-2/" + term, "def", term, text)

    referral, = body(4)
    blocks["19-3/A"].new, = extract(r"\*\*A\.\*\* (.+)", referral)

    single, double = body(5)
    substitute(blocks["19-3/C"], *extract(
        r"In § 19-3C, strike “([^”]+)” and insert “([^”]+)” in its place\.", single))
    change = extract(r"In § 19-3F\(1\) and § 19-3F\(2\), strike “([^”]+)” "
                     r"in each paragraph and insert “([^”]+)” in its place\.", double)
    for key in ("19-3/F(1)", "19-3/F(2)"):
        substitute(blocks[key], *change)

    sentence, = body(6)
    blocks["19-3/D"].new += " " + sentence
    period, meaning = body(7)
    text, = extract(r"\*\*\(3\)\*\* (.+)", period)
    extract(r"For purposes of this paragraph \(3\), .+", meaning)
    blocks["19-3/F(3)"].new = None
    after = insert("19-3/F(3)", "19-3/F(3)/new", "num", "(3)", text)
    after = insert(after, "19-3/F(3)/terms", "num", "", meaning)

    continuing, = body(8)
    heading, text = extract(r"\*\*G\. (.+?)\*\* (.+)", continuing)
    insert(after, "19-3/G", "sub", "G.", f"**{heading}** {text}")

    for n, section, letters in ((9, "19-8", "ABCDEF"), (10, "19-9", "ABC")):
        title, *subsections = body(n)
        heading, = extract(r"\*\*§ " + section + r"\. (.+)\*\*", title)
        if n == 9:
            blocks[section].new = heading
            after = section
        else:
            after = insert("19-8/F", section, "section", "§ 19-9.", heading)
        for letter, paragraph in zip(letters, subsections, strict=True):
            text, = extract(r"\*\*" + letter + r"\.\*\* (.+)", paragraph)
            if (section, letter) == ("19-8", "B"):
                # Show the previous notice provision beside its replacement in B.
                extract(r"Prior to inclusion of .+", text)
                after = "19-8/1"
                notice = blocks[after]
                notice.kind, notice.new_label, notice.new = "sub", "B.", text
            else:
                after = insert(after, f"{section}/{letter}", "sub", letter + ".", text)
