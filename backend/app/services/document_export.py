"""Render one block list to Markdown, DOCX and PDF.

The manuscript is generated once as blocks, then rendered. This keeps the three
formats identical in content: no format gets its own numbers. DOCX is written as
Office Open XML with the standard library; the PDF is a plain, paginated text
layout (Helvetica/Courier) with tables drawn as aligned rows. Figures are served
as SVG by the API and referenced in every format.
"""
from __future__ import annotations

import io
import textwrap
import zipfile
from xml.sax.saxutils import escape


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
def _md_cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_markdown(blocks: list[dict]) -> str:
    lines: list[str] = []
    for block in blocks:
        kind = block["type"]
        if kind == "title":
            lines += [f"# {block['text']}", ""]
        elif kind == "heading":
            lines += [f"{'#' * (block['level'] + 1)} {block['text']}", ""]
        elif kind == "paragraph":
            lines += [block["text"], ""]
        elif kind == "list":
            lines += [f"- {item}" for item in block["items"]] + [""]
        elif kind == "equation":
            lines += ["```", f"{block['text']}    ({block['label']})", "```", ""]
        elif kind == "table":
            lines.append(f"**{block['caption']}**")
            lines.append("")
            lines.append("| " + " | ".join(_md_cell(h) for h in block["headers"]) + " |")
            lines.append("| " + " | ".join("---" for _ in block["headers"]) + " |")
            for row in block["rows"]:
                lines.append("| " + " | ".join(_md_cell(c) for c in row) + " |")
            lines.append("")
        elif kind == "figure":
            lines += [
                f"**{block['title']}**",
                "",
                f"![{block['caption']}]({block['path']})",
                "",
                f"*{block['caption']} Source data: research snapshot, figure `{block['evidence'].get('figure')}`.*",
                "",
            ]
        elif kind == "note":
            lines += [f"> {block['text']}", ""]
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# DOCX (Office Open XML, standard library only)
# ---------------------------------------------------------------------------
_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _run(text: str, bold: bool = False, mono: bool = False) -> str:
    props = ""
    if bold:
        props += "<w:b/>"
    if mono:
        props += '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>'
    return (
        f"<w:r><w:rPr>{props}</w:rPr><w:t xml:space=\"preserve\">{escape(str(text))}</w:t></w:r>"
    )


def _para(text: str, style: str | None = None, bold: bool = False, mono: bool = False) -> str:
    props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{props}{_run(text, bold=bold, mono=mono)}</w:p>"


def _docx_table(headers: list[str], rows: list[list[str]]) -> str:
    border = (
        "<w:tblBorders>"
        + "".join(
            f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="BBBBBB"/>'
            for side in ("top", "left", "bottom", "right", "insideH", "insideV")
        )
        + "</w:tblBorders>"
    )
    out = [
        '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>',
        border,
        '<w:tblLayout w:type="autofit"/></w:tblPr>',
        "<w:tr>" + "".join(
            f"<w:tc><w:tcPr><w:shd w:val=\"clear\" w:fill=\"F2F2F2\"/></w:tcPr>"
            f"{_para(h, bold=True)}</w:tc>"
            for h in headers
        ) + "</w:tr>",
    ]
    for row in rows:
        out.append("<w:tr>" + "".join(
            f"<w:tc>{_para(str(cell))}</w:tc>" for cell in row
        ) + "</w:tr>")
    out.append("</w:tbl>")
    out.append("<w:p/>")
    return "".join(out)


_STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{_NS}">
  <w:docDefaults><w:rPrDefault><w:rPr>
    <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri"/>
    <w:sz w:val="21"/><w:szCs w:val="21"/>
  </w:rPr></w:rPrDefault></w:docDefaults>
  <w:style w:type="paragraph" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
  <w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/>
    <w:rPr><w:b/><w:sz w:val="40"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>
    <w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/>
    <w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/>
    <w:rPr><w:b/><w:sz w:val="23"/></w:rPr></w:style>
</w:styles>"""


def render_docx(blocks: list[dict]) -> bytes:
    body: list[str] = []
    for block in blocks:
        kind = block["type"]
        if kind == "title":
            body.append(_para(block["text"], "Title"))
        elif kind == "heading":
            body.append(_para(block["text"], f"Heading{min(block['level'], 3)}"))
        elif kind == "paragraph":
            body.append(_para(block["text"]))
        elif kind == "list":
            for item in block["items"]:
                body.append(_para(f"• {item}"))
        elif kind == "equation":
            body.append(_para(f"{block['text']}    ({block['label']})", mono=True))
        elif kind == "table":
            body.append(_para(block["caption"], bold=True))
            body.append(_docx_table(block["headers"], block["rows"]))
        elif kind == "figure":
            body.append(_para(block["title"], bold=True))
            body.append(_para(
                f"{block['caption']} Figure file: {block['path']} "
                f"(research snapshot {block['evidence'].get('snapshot_uid')})"
            ))
        elif kind == "note":
            body.append(_para(block["text"], mono=True))

    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{_NS}"><w:body>'
        + "".join(body)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
          '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr>'
          "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
        'officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-'
        'officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", content_types)
        package.writestr("_rels/.rels", rels)
        package.writestr("word/document.xml", document)
        package.writestr("word/styles.xml", _STYLES)
        package.writestr("word/_rels/document.xml.rels", doc_rels)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# PDF (plain paginated text, standard library only)
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = 595.28, 841.89
MARGIN = 56.0
BODY = 10.5
LEADING = 14.0


def _escape_pdf(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _encode(text: str) -> str:
    return _escape_pdf(text.encode("latin-1", "replace").decode("latin-1"))


def _wrap(text: str, size: float, width: float, factor: float = 0.52) -> list[str]:
    limit = max(8, int(width / (size * factor)))
    return textwrap.wrap(text, width=limit, break_long_words=True) or [""]


class _Pdf:
    def __init__(self) -> None:
        self.pages: list[list[str]] = []
        self.current: list[str] = []
        self.y = PAGE_H - MARGIN

    def new_page(self) -> None:
        if self.current:
            self.pages.append(self.current)
        self.current = []
        self.y = PAGE_H - MARGIN

    def need(self, height: float) -> None:
        if self.y - height < MARGIN:
            self.new_page()

    def text(self, value: str, size: float = BODY, bold: bool = False,
             mono: bool = False, indent: float = 0.0) -> None:
        font = "F3" if mono else ("F2" if bold else "F1")
        factor = 0.6 if mono else 0.52
        for line in _wrap(value, size, PAGE_W - 2 * MARGIN - indent, factor):
            self.need(size * 1.3)
            self.current.append(
                f"BT /{font} {size:.1f} Tf 1 0 0 1 {MARGIN + indent:.2f} {self.y:.2f} Tm "
                f"({_encode(line)}) Tj ET"
            )
            self.y -= size * 1.35
        self.y -= 3

    def space(self, height: float) -> None:
        self.need(height)
        self.y -= height

    def table(self, headers: list[str], rows: list[list[str]]) -> None:
        size = 7.0
        usable = PAGE_W - 2 * MARGIN
        all_rows = [headers] + rows
        widths = []
        for index in range(len(headers)):
            longest = max(len(str(row[index])) for row in all_rows) if all_rows else 6
            widths.append(max(5, min(longest, 28)))
        total = sum(widths)
        column_w = [usable * w / total for w in widths]
        for position, row in enumerate(all_rows):
            cells = []
            for index, value in enumerate(row):
                limit = max(4, int(column_w[index] / (size * 0.6)) - 1)
                text = str(value)
                cells.append(text if len(text) <= limit else text[: max(1, limit - 1)] + "…")
            self.need(size * 1.6)
            x = MARGIN
            for index, cell in enumerate(cells):
                self.current.append(
                    f"BT /F3 {size:.1f} Tf 1 0 0 1 {x:.2f} {self.y:.2f} Tm "
                    f"({_encode(cell)}) Tj ET"
                )
                x += column_w[index]
            self.y -= size * 1.55
            if position == 0:
                self.current.append(
                    f"0.6 w {MARGIN:.2f} {self.y + 3:.2f} m {PAGE_W - MARGIN:.2f} {self.y + 3:.2f} l S"
                )
        self.y -= 4

    def finish(self) -> list[str]:
        if self.current:
            self.pages.append(self.current)
        if not self.pages:
            self.pages = [[]]
        return self.pages


def render_pdf(blocks: list[dict]) -> bytes:
    pdf = _Pdf()
    for block in blocks:
        kind = block["type"]
        if kind == "title":
            pdf.text(block["text"], size=17, bold=True)
            pdf.space(4)
        elif kind == "heading":
            pdf.space(4)
            pdf.text(block["text"], size=13 if block["level"] == 1 else 11, bold=True)
        elif kind == "paragraph":
            pdf.text(block["text"], size=BODY)
        elif kind == "list":
            for item in block["items"]:
                pdf.text(f"• {item}", size=BODY, indent=8)
        elif kind == "equation":
            pdf.text(f"{block['text']}    ({block['label']})", size=9, mono=True, indent=8)
        elif kind == "table":
            pdf.text(block["caption"], size=9.5, bold=True)
            pdf.table(block["headers"], block["rows"])
            pdf.space(4)
        elif kind == "figure":
            pdf.text(block["title"], size=9.5, bold=True)
            pdf.text(
                f"{block['caption']} Figure file: {block['path']} "
                f"(research snapshot {block['evidence'].get('snapshot_uid')}).",
                size=8.5,
            )
        elif kind == "note":
            pdf.text(block["text"], size=8, mono=True)

    pages = pdf.finish()
    objects: list[bytes] = []

    def add_object(data: str | bytes) -> int:
        raw = data.encode("latin-1", "replace") if isinstance(data, str) else data
        objects.append(raw)
        return len(objects)  # 1-based object number

    font_helvetica = add_object("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    font_bold = add_object("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    font_courier = add_object("<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")
    catalog_number = add_object("<< /Type /Catalog /Pages 5 0 R >>")
    pages_number = add_object("")  # placeholder for Pages
    page_numbers: list[int] = []
    for content in pages:
        stream = "\n".join(content).encode("latin-1", "replace")
        content_number = add_object(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )
        page_numbers.append(add_object(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.2f} {PAGE_H:.2f}] "
            f"/Resources << /Font << /F1 {font_helvetica} 0 R /F2 {font_bold} 0 R "
            f"/F3 {font_courier} 0 R >> >> /Contents {content_number} 0 R >>"
        ))

    kids = " ".join(f"{number} 0 R" for number in page_numbers)
    objects[pages_number - 1] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_numbers)} >>".encode()
    )

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, raw in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode())
        out.write(raw)
        out.write(b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n".encode())
    out.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_number} 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n".encode()
    )
    return out.getvalue()
