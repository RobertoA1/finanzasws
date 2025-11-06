from __future__ import annotations

import io
import pandas as pd
from datetime import datetime
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib import colors
import base64


def df_to_table(df: pd.DataFrame, font_size: int = 8):
    data = [df.columns.tolist()] + df.round(2).values.tolist()
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), font_size),
        ("FONTSIZE", (0, 1), (-1, -1), font_size),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))
    return t


def build_pdf_report(
    title: str,
    sections: list[dict],
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A3), rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
    styles = getSampleStyleSheet()
    story = []
    title_style = ParagraphStyle(
        name="CustomTitle",
        parent=styles["Heading1"],
        fontSize=24,
        spaceAfter=30,
        alignment=1,
    )
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 12))
    for sec in sections:
        if sec.get("title"):
            story.append(Paragraph(sec["title"], styles["Heading2"]))
            story.append(Spacer(1, 6))
        if sec.get("content"):
            for line in sec["content"].split("\n"):
                story.append(Paragraph(line, styles["Normal"]))
            story.append(Spacer(1, 12))
        if sec.get("df") is not None:
            if not sec["df"].empty:
                # Usar fuente más pequeña para tablas grandes
                font_sz = 6 if sec["df"].shape[1] > 8 else 8
                t = df_to_table(sec["df"], font_size=font_sz)
                story.append(t)
                story.append(Spacer(1, 12))
        if sec.get("chart_base64"):
            # Agregar gráfica desde base64
            img_data = base64.b64decode(sec["chart_base64"])
            img_buf = io.BytesIO(img_data)
            img = Image(img_buf, width=10*inch, height=5*inch)
            story.append(img)
            story.append(Spacer(1, 12))
        if sec.get("page_break"):
            story.append(PageBreak())
    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
