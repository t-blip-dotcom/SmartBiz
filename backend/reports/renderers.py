import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _cell(v):
    return f"{v:,.2f}" if isinstance(v, float) else str(v)


def to_xlsx(rep, business_name, filename):
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"[:30]
    ws.append([business_name])
    ws.append([rep["title"]])
    ws.append([f"Period: {rep['period']}"])
    for k, v in rep["summary"]:
        ws.append([k, v])
    ws.append([])
    ws.append(rep["columns"])
    hdr = ws.max_row
    for c in ws[hdr]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0F766E")
    for r in rep["rows"]:
        ws.append(r)
    ws.append([])
    ws.append([rep["note"]])
    ws["A1"].font = Font(bold=True, size=14)
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 3, 45)
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
    return resp


def to_pdf(rep, business_name, filename):
    buf = io.BytesIO()
    wide = len(rep["columns"]) > 5
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4) if wide else A4, title=rep["title"],
                            leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30)
    st = getSampleStyleSheet()
    els = [Paragraph(business_name, st["Title"]), Paragraph(rep["title"], st["Heading2"]),
           Paragraph(f"Period: {rep['period']}", st["Normal"]), Spacer(1, 10)]
    if rep["summary"]:
        t = Table([[k, v] for k, v in rep["summary"]], hAlign="LEFT")
        t.setStyle(TableStyle([("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 10),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        els += [t, Spacer(1, 12)]
    if rep["rows"]:
        data = [rep["columns"]] + [[_cell(c) for c in r] for r in rep["rows"]]
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")])]))
        els.append(t)
    else:
        els.append(Paragraph("No records for this period.", st["Normal"]))
    els += [Spacer(1, 12), Paragraph(rep["note"], st["Italic"])]
    doc.build(els)
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
    return resp
