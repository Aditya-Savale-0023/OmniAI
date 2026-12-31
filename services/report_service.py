"""
Report Service — PDF report generation using ReportLab.
"""

import os
import logging
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER

from services.sql_service import get_last_response

logger = logging.getLogger(__name__)

# Track last generated PDF for auto-attachment to email drafts
_last_pdf_path: str | None = None


def generate_report(title: str = "Data Report", confirm: bool = False) -> dict:
    """Generate a report from the last SQL query results."""
    last_response = get_last_response()

    if not last_response or not last_response.get("data"):
        return {
            "status": "error",
            "error": "No data available. Run a query first.",
            "text": "❌ No data available for report. Please run a query first.",
        }

    if not confirm:
        # Return preview
        return {
            "status": "success",
            "preview": {
                "title": last_response.get("title", title),
                "summary": last_response.get("summary", ""),
                "sql": last_response.get("sql", ""),
                "data_count": len(last_response.get("data", [])),
                "has_chart": last_response.get("chart_config") is not None,
            },
            "text": "📄 Report preview ready. Click 'Generate PDF' to download.",
        }

    # Generate chart image from chart_config if no chart_path exists
    chart_path = last_response.get("chart_path")
    chart_config = last_response.get("chart_config")

    if not chart_path and chart_config:
        try:
            import plotly.graph_objects as go
            import plotly.io as pio

            os.makedirs("reports/charts", exist_ok=True)
            from datetime import datetime as _dt
            timestamp = _dt.now().strftime("%Y%m%d_%H%M%S")
            chart_path = f"reports/charts/report_{timestamp}.png"

            fig = go.Figure(chart_config)
            fig.update_layout(
                height=400,
                width=700,
                paper_bgcolor="white",
                plot_bgcolor="#f8fafc",
                font=dict(color="#1e293b", size=11),
                title=dict(font=dict(size=14, color="#6366f1")),
                margin=dict(l=60, r=40, t=60, b=60),
            )
            pio.write_image(fig, chart_path, format="png", scale=2)
            logger.info(f"Chart image rendered for report: {chart_path}")
        except Exception as e:
            logger.warning(f"Failed to render chart image for report: {e}")
            chart_path = None

    # Generate PDF
    pdf_path = _build_pdf(
        title=last_response.get("title", title),
        summary=last_response.get("summary"),
        data=last_response.get("data"),
        sql=last_response.get("sql"),
        chart_path=chart_path,
    )

    if pdf_path:
        global _last_pdf_path
        _last_pdf_path = pdf_path
        return {
            "status": "success",
            "pdf_path": pdf_path,
            "text": "✅ PDF report generated! Download starting...",
        }

    return {"status": "error", "error": "PDF generation failed", "text": "❌ Failed to generate PDF."}


def _build_pdf(title: str, summary: str = None, data: list = None,
               sql: str = None, chart_path: str = None) -> str | None:
    """Build the actual PDF document."""
    try:
        os.makedirs("reports", exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = title.replace(" ", "_").replace("/", "_")[:50]
        pdf_path = f"reports/{safe_title}_{timestamp}.pdf"

        doc = SimpleDocTemplate(
            pdf_path, pagesize=letter,
            rightMargin=0.75 * inch, leftMargin=0.75 * inch,
            topMargin=inch, bottomMargin=0.75 * inch,
        )

        elements = []
        styles = getSampleStyleSheet()

        # Title
        title_style = ParagraphStyle(
            "RTitle", parent=styles["Heading1"], fontSize=24,
            textColor=colors.HexColor("#6366f1"), spaceAfter=30,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        )
        elements.append(Paragraph(title, title_style))
        elements.append(Spacer(1, 0.1 * inch))

        # Date
        date_text = f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}"
        elements.append(Paragraph(date_text, styles["BodyText"]))
        elements.append(Spacer(1, 0.3 * inch))

        # Heading style
        heading_style = ParagraphStyle(
            "RHeading", parent=styles["Heading2"], fontSize=16,
            textColor=colors.HexColor("#6366f1"), spaceAfter=12, spaceBefore=12,
        )

        # Summary
        if summary:
            elements.append(Paragraph("Executive Summary", heading_style))
            elements.append(Paragraph(summary, styles["BodyText"]))
            elements.append(Spacer(1, 0.2 * inch))

        # SQL
        if sql:
            elements.append(Paragraph("SQL Query", heading_style))
            sql_style = ParagraphStyle(
                "SQL", parent=styles["Code"], fontSize=9, fontName="Courier",
                backColor=colors.HexColor("#f1f5f9"),
            )
            elements.append(Paragraph(f"<pre>{sql}</pre>", sql_style))
            elements.append(Spacer(1, 0.2 * inch))

        # Chart image
        if chart_path and os.path.exists(chart_path):
            elements.append(Paragraph("Visualization", heading_style))
            img = Image(chart_path)
            img.drawHeight = 4 * inch
            img.drawWidth = 6 * inch
            elements.append(img)
            elements.append(Spacer(1, 0.3 * inch))

        # Data table
        if data:
            elements.append(Paragraph("Data Table", heading_style))
            columns = list(data[0].keys())[:6]
            table_data = [[c.replace("_", " ").title() for c in columns]]

            for row in data[:50]:
                table_data.append([str(row.get(c, "N/A"))[:30] for c in columns])

            col_width = 6.5 * inch / len(columns)
            table = Table(table_data, colWidths=[col_width] * len(columns))
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]))
            elements.append(table)

        # Page numbers
        def add_page_num(canvas, doc):
            canvas.saveState()
            canvas.setFont("Helvetica", 9)
            canvas.drawRightString(7.5 * inch, 0.5 * inch, f"Page {canvas.getPageNumber()}")
            canvas.restoreState()

        doc.build(elements, onFirstPage=add_page_num, onLaterPages=add_page_num)
        logger.info(f"PDF report generated: {pdf_path}")
        return pdf_path

    except Exception as e:
        logger.error(f"PDF generation failed: {e}")
        return None


def get_last_pdf_path() -> str | None:
    """Get the most recently generated PDF path (for auto-attachment to emails)."""
    global _last_pdf_path
    if _last_pdf_path and os.path.exists(_last_pdf_path):
        return _last_pdf_path
    return None


def clear_last_pdf_path():
    """Clear the stored PDF path after it's been attached."""
    global _last_pdf_path
    _last_pdf_path = None


def list_stored_reports() -> list[dict]:
    """List all PDF reports stored in the reports/ directory."""
    reports_dir = "reports"
    if not os.path.isdir(reports_dir):
        return []

    results = []
    for fname in sorted(os.listdir(reports_dir), reverse=True):
        if not fname.lower().endswith(".pdf"):
            continue
        fpath = os.path.join(reports_dir, fname)
        if not os.path.isfile(fpath):
            continue
        stat = os.stat(fpath)
        # Derive a human-readable title from the filename
        title = fname.rsplit("_", 2)[0].replace("_", " ") if "_" in fname else fname
        results.append({
            "filename": fname,
            "title": title,
            "size_bytes": stat.st_size,
            "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        })
    return results
