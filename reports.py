"""Monthly report exporters (CSV and PDF)."""
import csv, io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
import config


def to_csv(rep):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([f"{config.CLINIC_NAME} - Monthly Report", rep["label"]])
    w.writerow([])
    w.writerow(["Metric", "Value"])
    w.writerows(rep["summary"])
    w.writerow([])
    w.writerow(["Severity", "Screenings"])
    w.writerows(rep["dist"].items())
    w.writerow([])
    w.writerow(["Date", "Patient", "Age", "Diabetes", "DR Severity", "Referral", "Doctor notes"])
    for r in rep["rows"]:
        w.writerow([r["visit_date"], r["name"], r["age"], r["diabetes_type"], r["dr_severity"],
                    r["referral_status"], r["doctor_notes"] or ""])
    return out.getvalue().encode("utf-8-sig")


def to_pdf(rep):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30)
    st = getSampleStyleSheet()
    teal = colors.HexColor("#0f766e")

    def table(data, widths=None):
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), teal), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("FONTSIZE", (0, 0), (-1, -1), 9),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")])]))
        return t

    body = [Paragraph(f"{config.CLINIC_NAME} - Monthly Report", st["Title"]),
            Paragraph(rep["label"], st["Heading2"]),
            table([["Metric", "Value"]] + [[a, str(b)] for a, b in rep["summary"]], [300, 100]), Spacer(1, 14),
            Paragraph("Severity distribution (screenings this month)", st["Heading3"]),
            table([["Severity", "Count"]] + [[k, str(v)] for k, v in rep["dist"].items()], [300, 100]), Spacer(1, 14),
            Paragraph("Screening details", st["Heading3"])]
    rows = [["Date", "Patient", "Age", "Diabetes", "Severity", "Referral"]]
    rows += [[r["visit_date"], r["name"], str(r["age"]), r["diabetes_type"], r["dr_severity"], r["referral_status"]]
             for r in rep["rows"]] or [["-", "No screenings this month", "", "", "", ""]]
    body.append(table(rows))
    doc.build(body)
    return buf.getvalue()
