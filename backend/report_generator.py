from __future__ import annotations

from typing import Any

from utils.pdf_exporter import render_session_pdf


def generate_pdf_report(session_summary: dict[str, Any], readings: list[dict[str, Any]]) -> bytes:
    return render_session_pdf(session_summary, readings)
