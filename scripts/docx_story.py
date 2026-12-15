"""Render ReportLab paragraphs as WordprocessingML with the standard library."""

import sys
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.platypus import Paragraph

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

FAMILIES = {"Times": "Times New Roman", "Helvetica": "Arial"}
JC = {TA_CENTER: "center", TA_RIGHT: "right", TA_JUSTIFY: "both"}
FOOTER_COLOR = "6B6B6B"

# Page geometry, matching the PDF scripts' SimpleDocTemplate: US letter,
# 0.75 in side and top margins, 0.85 in bottom margin, footer at 0.5 in.
PAGE_W, PAGE_H = 12240, 15840
MARGIN, MARGIN_BOTTOM, FOOTER_FROM_EDGE = 1080, 1224, 720


def twips(points):
    return round(points * 20)


def font(name):
    """Return (family, bold, italic) for a ReportLab standard font name."""
    base, _, variant = name.partition("-")
    if base not in FAMILIES:
        sys.exit(f"docx_story: no Word mapping for font {name!r}")
    return FAMILIES[base], "Bold" in variant, variant.endswith(("Italic", "Oblique"))


def hex_color(value):
    """Return RRGGBB for a ReportLab color or a '#rrggbb' string."""
    if value is None:
        return None
    if isinstance(value, str):
        return value.lstrip("#").upper()
    return value.hexval()[2:].upper()


class Runs(HTMLParser):
    """Parse ReportLab paragraph markup into (text, format) runs."""

    def __init__(self, style):
        super().__init__(convert_charrefs=True)
        family, bold, italic = font(style.fontName)
        self.stack = [{"family": family, "b": bold, "i": italic, "strike": False,
                       "size": style.fontSize, "color": hex_color(style.textColor), "bg": None}]
        self.runs = []

    def handle_starttag(self, tag, attrs):
        fmt = dict(self.stack[-1])
        attrs = dict(attrs)
        if tag == "br":
            self.runs.append((None, fmt))
            return
        if tag == "b":
            fmt["b"] = True
        elif tag == "i":
            fmt["i"] = True
        elif tag == "strike":
            fmt["strike"] = True
        elif tag == "font":
            unknown = set(attrs) - {"name", "size", "color", "backcolor"}
            if unknown:
                sys.exit(f"docx_story: unsupported <font> attributes {sorted(unknown)}")
            if "name" in attrs:
                family, bold, italic = font(attrs["name"])
                fmt.update(family=family, b=fmt["b"] or bold, i=fmt["i"] or italic)
            if "size" in attrs:
                fmt["size"] = float(attrs["size"])
            if "color" in attrs:
                fmt["color"] = hex_color(attrs["color"])
            if "backcolor" in attrs:
                fmt["bg"] = hex_color(attrs["backcolor"])
        else:
            sys.exit(f"docx_story: unsupported markup tag <{tag}>")
        self.stack.append(fmt)

    def handle_startendtag(self, tag, attrs):
        if tag != "br":
            sys.exit(f"docx_story: unsupported markup tag <{tag}/>")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag != "br":
            self.stack.pop()

    def handle_data(self, data):
        if data:
            self.runs.append((data, self.stack[-1]))


def run_xml(text, fmt):
    props = [f'<w:rFonts w:ascii="{fmt["family"]}" w:hAnsi="{fmt["family"]}" w:cs="{fmt["family"]}"/>']
    if fmt["b"]:
        props.append("<w:b/>")
    if fmt["i"]:
        props.append("<w:i/>")
    if fmt["strike"]:
        props.append("<w:strike/>")
    if fmt["color"] and fmt["color"] != "000000":
        props.append(f'<w:color w:val="{fmt["color"]}"/>')
    size = round(fmt["size"] * 2)
    props.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
    if fmt["bg"]:
        props.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{fmt["bg"]}"/>')
    content = "<w:br/>" if text is None else f'<w:t xml:space="preserve">{escape(text)}</w:t>'
    return f"<w:r><w:rPr>{''.join(props)}</w:rPr>{content}</w:r>"


def paragraph_xml(flowable):
    if not isinstance(flowable, Paragraph):
        sys.exit(f"docx_story: unsupported flowable {type(flowable).__name__}")
    style = flowable.style
    props = []
    if getattr(style, "keepWithNext", 0):
        props.append("<w:keepNext/>")
    if style.backColor is not None:
        props.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{hex_color(style.backColor)}"/>')
    props.append(f'<w:spacing w:before="{twips(style.spaceBefore)}" w:after="{twips(style.spaceAfter)}" '
                 f'w:line="{twips(style.leading)}" w:lineRule="atLeast"/>')
    left, first = twips(style.leftIndent), twips(style.firstLineIndent)
    indent = f'w:left="{left}" w:right="{twips(style.rightIndent)}"'
    if first < 0:
        indent += f' w:hanging="{-first}"'
    elif first > 0:
        indent += f' w:firstLine="{first}"'
    props.append(f"<w:ind {indent}/>")
    props.append(f'<w:jc w:val="{JC.get(style.alignment, "left")}"/>')
    parser = Runs(style)
    parser.feed(flowable.text)
    parser.close()
    runs = "".join(run_xml(text, fmt) for text, fmt in parser.runs)
    return f"<w:p><w:pPr>{''.join(props)}</w:pPr>{runs}</w:p>"


def footer_xml(label):
    rpr = (f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>'
           f'<w:color w:val="{FOOTER_COLOR}"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>')
    right_tab = PAGE_W - 2 * MARGIN
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{W_NS}"><w:p><w:pPr><w:tabs><w:tab w:val="right" w:pos="{right_tab}"/></w:tabs>'
        f'<w:spacing w:before="0" w:after="0"/></w:pPr>'
        f'<w:r>{rpr}<w:t xml:space="preserve">{escape(label)}</w:t></w:r>'
        f'<w:r>{rpr}<w:tab/><w:t xml:space="preserve">Page </w:t></w:r>'
        f'<w:r>{rpr}<w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r>{rpr}<w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        f'<w:r>{rpr}<w:fldChar w:fldCharType="separate"/></w:r>'
        f'<w:r>{rpr}<w:t>1</w:t></w:r>'
        f'<w:r>{rpr}<w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'
    )


def document_xml(story):
    body = "".join(paragraph_xml(f) for f in story)
    sect = (f'<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/>'
            f'<w:pgSz w:w="{PAGE_W}" w:h="{PAGE_H}"/>'
            f'<w:pgMar w:top="{MARGIN}" w:right="{MARGIN}" w:bottom="{MARGIN_BOTTOM}" w:left="{MARGIN}" '
            f'w:header="{FOOTER_FROM_EDGE}" w:footer="{FOOTER_FROM_EDGE}" w:gutter="0"/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}"><w:body>{body}{sect}</w:body></w:document>')


CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/footer1.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
    '<Override PartName="/docProps/core.xml" '
    'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
    '</Types>'
)

PACKAGE_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    'officeDocument" Target="word/document.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/'
    'core-properties" Target="docProps/core.xml"/>'
    '</Relationships>'
)

DOCUMENT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    'footer" Target="footer1.xml"/>'
    '</Relationships>'
)


def core_xml(title):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f'<dc:title>{escape(title)}</dc:title>'
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
        '</cp:coreProperties>'
    )


def write_docx(path, title, story, footer_label):
    """Write story (a list of ReportLab Paragraphs) to path as a .docx.

    Call before passing the same story to a ReportLab doc.build, which
    consumes the list.
    """
    document = document_xml(story)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", PACKAGE_RELS)
        z.writestr("docProps/core.xml", core_xml(title))
        z.writestr("word/document.xml", document)
        z.writestr("word/_rels/document.xml.rels", DOCUMENT_RELS)
        z.writestr("word/footer1.xml", footer_xml(footer_label))
