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


# Reviewed instruction headings. Each numbered instruction must use one of these, in any
# order. Add a heading only after checking how amend() applies it to the baseline.
# Paragraph counts, subsection letters and quoted text come from the motion.
REVIEWED = {
    "In § 19-2, strike the definition of DEMOLITION and insert the following.",
    "In § 19-2, amend the definition of SIGNIFICANT BUILDING as follows.",
    "In § 19-2, insert the following definition in alphabetical order.",
    "In § 19-2, insert the following definitions in alphabetical order.",
    "In § 19-3, strike Subsection A and insert the following.",
    "In § 19-3, make the following substitutions.",
    "At the end of § 19-3D, insert the following.",
    "Strike § 19-3F(3) and insert the following.",
    "After § 19-3F, insert the following subsection.",
    "After § 19-3G, insert the following subsection.",
    "Amend § 19-8 as follows.",
    "At the end of § 19-8, insert the following.",
    "Strike § 19-8 in its entirety and insert the following.",
    "After § 19-8, insert the following section.",
}

# Display only. When a replaced section keeps an old provision's wording in a new
# subsection, show the two side by side instead of a separate deletion and insertion.
PAIRED = {"19-8/1": "Prior to inclusion of "}

REF = r"§ (\d+-\d+)([A-Z]?)((?:\(\d+\))?)"


class MotionError(ValueError):
    pass


def extract(pattern, text, what="text"):
    match = re.fullmatch(pattern, text)
    if not match:
        raise MotionError(f"Unexpected {what}: {text[:80]!r}")
    return match.groups()


def ref_key(ref):
    section, letter, number = extract(REF, ref, "provision reference")
    return "/".join(filter(None, (section, letter + number)))


def substitute(block, old, new=""):
    if block.new is None or block.new.count(old) != 1:
        raise MotionError(f"Expected “{old}” exactly once in {block.key}")
    block.new = block.new.replace(old, new)


def amend(chapter, steps):
    """Modify a fresh baseline in place, one numbered instruction at a time."""
    if not steps:
        raise MotionError("The motion has no numbered instructions")
    for n, step in enumerate(steps, 1):
        try:
            if step.text not in REVIEWED:
                raise MotionError("Heading is not in REVIEWED in scripts/chapter.py. "
                                  "Check how it applies before adding it.")
            Instruction(chapter, step).apply()
        except MotionError as error:
            raise MotionError(f"Instruction {n} (“{step.text}”): {error}") from None


class Instruction:
    def __init__(self, chapter, step):
        self.chapter, self.step = chapter, step

    # Lookup and insertion

    def block(self, key):
        found = [b for b in self.chapter if b.key == key]
        if len(found) != 1:
            raise MotionError(f"No single provision {key} in the baseline")
        return found[0]

    def unchanged(self, key):
        block = self.block(key)
        if block.new != block.old:
            raise MotionError(f"{key} was already changed by an earlier instruction")
        return block

    def last_within(self, key):
        """Return the last block of a provision, including its subparts and insertions."""
        inside = [b for b in self.chapter
                  if b.key == key or b.key.startswith((key + "/", key + "("))]
        if not inside:
            raise MotionError(f"No provision {key} in the baseline")
        return inside[-1]

    def insert(self, after, key, kind, label, text):
        if any(b.key == key for b in self.chapter):
            raise MotionError(f"{key} already exists")
        block = Block(key, kind, "", None, text, new_label=label)
        self.chapter.insert(self.chapter.index(after) + 1, block)
        return block

    def quotes(self):
        if not self.step.body or any(k != "quote" for k, _ in self.step.body):
            raise MotionError("Expected only quoted paragraphs (lines starting with >)")
        return [text for _, text in self.step.body]

    def items(self):
        if not self.step.body or any(k != "alpha" for k, _ in self.step.body):
            raise MotionError("Expected only lettered sub-steps (a., b., …)")
        return [text for _, text in self.step.body]

    def definition(self, section, term):
        found = [b for b in self.chapter if b.kind == "def" and b.key.startswith(section + "/")
                 and term in (b.label, b.new_label)]
        if len(found) != 1:
            raise MotionError(f"No single definition of {term} in § {section}")
        return found[0]

    def def_items(self, definition):
        start = self.chapter.index(definition) + 1
        found = []
        for block in self.chapter[start:]:
            if block.kind != "def_item":
                break
            found.append(block)
        return found

    # Instruction forms

    def apply(self):
        text = self.step.text
        forms = (
            (rf"In § (\d+-\d+), strike the definition of ([A-Z][A-Z ]+) and insert the following\.",
             self.replace_definition),
            (rf"In § (\d+-\d+), amend the definition of ([A-Z][A-Z ]+) as follows\.",
             self.amend_definition),
            (r"In § (\d+-\d+), insert the following definitions? in alphabetical order\.",
             self.insert_definitions),
            (r"In § (\d+-\d+), make the following substitutions\.", self.substitutions),
            (rf"In § (\d+-\d+), strike Subsection ([A-Z]) and insert the following\.",
             lambda section, letter: self.replace(f"{section}/{letter}")),
            (rf"Strike ({REF}) and insert the following\.",
             lambda ref, *_: self.replace(ref_key(ref))),
            (rf"At the end of ({REF}), insert the following\.",
             lambda ref, *_: self.append(ref_key(ref), " ".join(self.quotes()))),
            (r"Amend § (\d+-\d+) as follows\.", self.amend_section),
            (rf"Strike § (\d+-\d+) in its entirety and insert the following\.", self.replace_section),
            (rf"After ({REF}), insert the following subsection\.",
             lambda ref, *_: self.insert_subsection(ref_key(ref))),
            (r"After § (\d+-\d+), insert the following section\.", self.insert_section),
        )
        for pattern, handler in forms:
            if match := re.fullmatch(pattern, text):
                return handler(*match.groups())
        raise MotionError("Unsupported instruction form")

    def replace_definition(self, section, term):
        paragraphs = self.quotes()
        if len(paragraphs) != 1:
            raise MotionError("Expected one quoted definition")
        text = paragraphs[0]
        block = self.definition(section, term)
        if block.new != block.old:
            raise MotionError(f"{term} was already changed by an earlier instruction")
        block.new, = extract(r"\*\*" + re.escape(term) + r"\*\* — (.+)", text, "definition")

    def amend_definition(self, section, term):
        definition = self.definition(section, term)
        items = {b.label.rstrip("."): b for b in self.def_items(definition)}

        def paragraph(target):
            if target == "the introductory text":
                return [definition]
            letter, = extract(r"paragraph ([A-Z])", target, "paragraph reference")
            if letter not in items:
                raise MotionError(f"{term} has no paragraph {letter}")
            return [items[letter]]

        for text in self.items():
            self.edit(text, r"the introductory text|paragraph [A-Z]", paragraph)

    def substitutions(self, section):
        def provisions(target):
            keys = [ref_key(ref) for ref in re.split(r",? and |, ", target)]
            if any(not key.startswith(section + "/") for key in keys):
                raise MotionError(f"Substitution outside § {section}: {target}")
            return [self.block(key) for key in keys]

        one = r"§ \d+-\d+[A-Z]?(?:\(\d+\))?"
        for text in self.items():
            self.edit(text, rf"{one}(?:(?:,|,? and) {one})*", provisions)

    def edit(self, text, target, resolve):
        """Apply one lettered strike, strike-and-insert or deletion."""
        if match := re.fullmatch(rf"Strike (?P<target>{target}) in its entirety\.", text):
            for block in resolve(match["target"]):
                if block.new != block.old:
                    raise MotionError(f"{block.key} was already changed")
                block.new = None
            return
        match = re.fullmatch(rf"In (?P<target>{target}), strike “(?P<old>[^”]+)”(?: in each paragraph)?"
                             rf"(?: and insert “(?P<new>[^”]+)”(?: in its place)?)?\.?", text)
        if not match:
            raise MotionError(f"Unsupported sub-step: {text[:80]!r}")
        for block in resolve(match["target"]):
            substitute(block, match["old"], match["new"] or "")

    def replace(self, key):
        block = self.unchanged(key)
        if self.last_within(key) is not block:
            raise MotionError(f"{key} has subparts. Strike them explicitly or extend scripts/chapter.py")
        first, *rest = self.quotes()
        label = re.escape(block.label)
        text, = extract(r"\*\*" + label + r"\*\* (.+)", first, f"opening for {block.label}")
        if not rest:
            block.new = text
            return
        block.new = None
        after = self.insert(block, key + "/new", block.kind, block.label, text)
        for i, paragraph in enumerate(rest, 2):
            after = self.insert(after, f"{key}/new/{i}", block.kind, "", paragraph)

    def amend_section(self, section):
        for text in self.items():
            if match := re.fullmatch(r"Strike the heading and insert “([^”]+)”", text):
                self.unchanged(section).new = match[1]
            elif match := re.fullmatch(r"At the end of the section, insert “([^”]+)”", text):
                self.append(section, match[1])
            elif match := re.fullmatch(r"In the first sentence, strike “([^”]+)” and insert “([^”]+)”\.?",
                                       text):
                self.edit_first_sentence(section, *match.groups())
            else:
                raise MotionError(f"Unsupported sub-step: {text[:80]!r}")

    def edit_first_sentence(self, section, old, new):
        paragraphs = [b for b in self.chapter if b.key.startswith(section + "/")]
        if len(paragraphs) != 1 or paragraphs[0].kind != "text":
            raise MotionError(f"Expected one unnumbered paragraph in § {section}")
        block = paragraphs[0]
        if old not in re.split(r"(?<=\.) (?=[A-Z])", block.new or "")[0]:
            raise MotionError(f"Expected “{old}” in the first sentence of § {section}")
        substitute(block, old, new)

    def append(self, key, text):
        block = self.block(key)
        if block.kind == "section":
            block = self.last_within(key)
            if block.kind != "text":
                raise MotionError(f"Expected a final unnumbered paragraph in § {key}")
        if block.new is None:
            raise MotionError(f"{key} was struck by an earlier instruction")
        block.new += " " + text

    def subsections(self, paragraphs):
        letters = []
        for i, paragraph in enumerate(paragraphs):
            letter, text = extract(r"\*\*([A-Z])\.\*\* (.+)", paragraph, "subsection")
            if letter != chr(65 + i):
                raise MotionError(f"Expected subsection {chr(65 + i)}, found {letter}")
            letters.append((letter, text))
        return letters

    def replace_section(self, section):
        heading_block = self.unchanged(section)
        title, *paragraphs = self.quotes()
        heading_block.new, = extract(r"\*\*§ " + re.escape(section) + r"\. (.+)\*\*", title,
                                     "section heading")
        old = [b for b in self.chapter if b.key.startswith(section + "/")]
        for block in old:
            block.new = None
        after = heading_block
        for letter, text in self.subsections(paragraphs):
            paired = next((b for b in old if b.new is None and PAIRED.get(b.key)
                           and text.startswith(PAIRED[b.key])), None)
            if paired:
                paired.kind, paired.new_label, paired.new = "sub", letter + ".", text
                after = paired
            else:
                after = self.insert(after, f"{section}/{letter}", "sub", letter + ".", text)

    def insert_subsection(self, key):
        first, *rest = self.quotes()
        letter, heading, text = extract(r"\*\*([A-Z])\.(?: (.+?))?\*\* (.+)", first, "subsection")
        section = key.split("/")[0]
        if heading:
            text = f"**{heading}** {text}"
        after = self.insert(self.last_within(key), f"{section}/{letter}", "sub", letter + ".", text)
        for i, paragraph in enumerate(rest, 2):
            after = self.insert(after, f"{section}/{letter}/{i}", "sub", "", paragraph)

    def insert_section(self, previous):
        title, *paragraphs = self.quotes()
        number, heading = extract(r"\*\*§ (\d+-\d+)\. (.+)\*\*", title, "section heading")
        after = self.insert(self.last_within(previous), number, "section", f"§ {number}.", heading)
        for letter, text in self.subsections(paragraphs):
            after = self.insert(after, f"{number}/{letter}", "sub", letter + ".", text)

    def insert_definitions(self, section):
        for paragraph in self.quotes():
            term, text = extract(r"\*\*([A-Z][A-Z ]+)\*\* — (.+)", paragraph, "definition")
            defs = [b for b in self.chapter if b.kind == "def" and b.key.startswith(section + "/")]
            if any(term in (b.label, b.new_label) for b in defs):
                raise MotionError(f"{term} is already defined")
            before = [b for b in defs if (b.new_label or b.label) < term]
            if not before:
                raise MotionError(f"{term} would be the first definition. Extend scripts/chapter.py")
            anchor = (self.def_items(before[-1]) or [before[-1]])[-1]
            self.insert(anchor, f"{section}/{term}", "def", term, text)
