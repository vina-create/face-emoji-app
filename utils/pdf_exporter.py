from __future__ import annotations

import io
from datetime import datetime
from typing import Any

from backend.config import EMOTIONS

try:
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.shapes import Drawing, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
except Exception as exc:  # pragma: no cover
    VerticalBarChart = None  # type: ignore
    Drawing = None  # type: ignore
    String = None  # type: ignore
    colors = None  # type: ignore
    letter = None  # type: ignore
    getSampleStyleSheet = None  # type: ignore
    PageBreak = Paragraph = SimpleDocTemplate = Spacer = Table = TableStyle = None  # type: ignore
    REPORTLAB_IMPORT_ERROR = exc
else:
    REPORTLAB_IMPORT_ERROR = None


def _format_duration(seconds: float) -> str:
    seconds = int(seconds or 0)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def render_session_pdf(session_summary: dict[str, Any], readings: list[dict[str, Any]]) -> bytes:
    if REPORTLAB_IMPORT_ERROR is not None:
        raise RuntimeError("ReportLab is required for PDF exports") from REPORTLAB_IMPORT_ERROR

    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph(
            f"FaceEmoji AI Session Report: {session_summary.get('session_id', 'Session')}",
            styles["Title"],
        )
    )
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Date/Time: {session_summary.get('started_at', datetime.utcnow().isoformat())}", styles["BodyText"]))
    story.append(Paragraph(f"Duration: {_format_duration(session_summary.get('session_duration_seconds', 0))}", styles["BodyText"]))
    story.append(Paragraph(f"Dominant Emotion: {session_summary.get('dominant_emotion', 'neutral').title()}", styles["BodyText"]))
    story.append(Paragraph(f"Total Readings: {session_summary.get('total_readings', 0)}", styles["BodyText"]))
    story.append(Paragraph(f"Average Confidence: {session_summary.get('average_confidence', 0) * 100:.1f}%", styles["BodyText"]))
    story.append(PageBreak())

    distribution = session_summary.get("distribution", {})
    drawing = Drawing(460, 280)
    drawing.add(String(0, 260, "Emotion Distribution", fontSize=18))
    chart = VerticalBarChart()
    chart.x = 40
    chart.y = 50
    chart.height = 180
    chart.width = 360
    chart.data = [[round(distribution.get(emotion, 0) * 100, 2) for emotion in EMOTIONS]]
    chart.categoryAxis.categoryNames = [emotion.title() for emotion in EMOTIONS]
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = 100
    chart.valueAxis.valueStep = 20
    chart.bars[0].fillColor = colors.HexColor("#6C63FF")
    drawing.add(chart)
    story.append(drawing)
    story.append(PageBreak())

    table_data = [["Timestamp", "Emotion", "Confidence", "Faces"]]
    for reading in readings:
        table_data.append(
            [
                reading.get("timestamp", ""),
                str(reading.get("emotion", "")).title(),
                f"{float(reading.get('confidence', 0)) * 100:.1f}%",
                str(reading.get("face_count", 1)),
            ]
        )

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14141F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F7F7FB")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (2, 1), (3, -1), "CENTER"),
            ]
        )
    )
    story.append(Paragraph("Session Readings", styles["Heading1"]))
    story.append(Spacer(1, 8))
    story.append(table)

    document.build(story)
    return buffer.getvalue()
