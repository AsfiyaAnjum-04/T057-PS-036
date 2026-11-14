"""Render docs/design.md to a readable PDF with the optional ReportLab package."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "design.md"
TARGET = ROOT / "docs" / "design.pdf"


def page(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(colors.HexColor("#20364b"))
    canvas.rect(0, height - 16 * mm, width, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawString(19 * mm, height - 10.5 * mm, "TEAM T057  /  PS-036 SYSTEM DESIGN")
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.setFont("Helvetica", 8)
    canvas.drawString(19 * mm, 11 * mm, "Airline Fare, Seat Inventory and Change/Cancel Engine")
    canvas.drawRightString(width - 19 * mm, 11 * mm, f"{doc.page}")
    canvas.restoreState()


def inline(text):
    text = text.replace("**", "").replace("`", "")
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def markdown_flowables(text):
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=23, leading=29, textColor=colors.HexColor("#17324d"), alignment=TA_LEFT, spaceAfter=10))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading1"], fontSize=16, leading=20, textColor=colors.HexColor("#1f5d7a"), spaceBefore=12, spaceAfter=6, keepWithNext=True))
    styles.add(ParagraphStyle(name="Subsection", parent=styles["Heading2"], fontSize=11, leading=15, textColor=colors.HexColor("#20364b"), spaceBefore=8, spaceAfter=4, keepWithNext=True))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=8.7, leading=12.2, spaceAfter=5))
    styles.add(ParagraphStyle(name="CodeBlock", parent=styles["Code"], fontName="Courier", fontSize=7.2, leading=9, backColor=colors.HexColor("#f1f5f9"), borderColor=colors.HexColor("#d6e0e8"), borderWidth=0.5, borderPadding=7, leftIndent=7, rightIndent=7, spaceBefore=3, spaceAfter=8))
    story = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            story.append(Preformatted("\n".join(code), styles["CodeBlock"]))
            i += 1
            continue
        if line.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [cell.strip() for cell in lines[i].strip("|").split("|")]
                if all(not cell.strip(":- ") for cell in cells):
                    i += 1
                    continue
                table_lines.append(cells)
                i += 1
            if table_lines:
                data = [[Paragraph(inline(cell), styles["BodySmall"]) for cell in row] for row in table_lines]
                widths = [48 * mm, 118 * mm] if len(table_lines[0]) == 2 else None
                table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f0f5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#17324d")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cad5df")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                story.extend([table, Spacer(1, 5)])
            continue
        if line.startswith("# "):
            story.extend([Spacer(1, 19 * mm), Paragraph(inline(line[2:]), styles["CoverTitle"])])
        elif line.startswith("## "):
            story.append(Paragraph(inline(line[3:]), styles["Section"]))
        elif line.startswith("### "):
            story.append(Paragraph(inline(line[4:]), styles["Subsection"]))
        elif line.startswith("- "):
            story.append(Paragraph("&#8226; " + inline(line[2:]), styles["BodySmall"]))
        elif line.strip() and line != "---":
            story.append(Paragraph(inline(line), styles["BodySmall"]))
        i += 1
    return story


def build():
    frame = Frame(19 * mm, 18 * mm, A4[0] - 38 * mm, A4[1] - 42 * mm, id="normal", leftPadding=0, rightPadding=0, topPadding=1 * mm, bottomPadding=0)
    doc = BaseDocTemplate(str(TARGET), pagesize=A4, leftMargin=19 * mm, rightMargin=19 * mm, topMargin=22 * mm, bottomMargin=18 * mm, title="PS-036 System Design", author="Team T057")
    doc.addPageTemplates([PageTemplate(id="design", frames=[frame], onPage=page)])
    doc.build(markdown_flowables(SOURCE.read_text(encoding="utf-8")))
    print(TARGET)


if __name__ == "__main__":
    build()

