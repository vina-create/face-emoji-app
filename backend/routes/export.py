from __future__ import annotations

from io import BytesIO

from flask import Blueprint, jsonify, request, send_file

from backend.report_generator import generate_pdf_report
from utils.csv_exporter import export_readings_to_csv
from utils.history_store import fetch_session
from utils.logger import get_logger

export_bp = Blueprint("export", __name__)
logger = get_logger("routes.export")


@export_bp.get("/export/csv")
def export_csv():
    session_id = request.args.get("session_id")
    if not session_id:
        return jsonify({"error": "session_id is required"}), 400
    session = fetch_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    csv_data = export_readings_to_csv(session["readings"])
    return send_file(
        BytesIO(csv_data.encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"{session_id}.csv",
    )


@export_bp.get("/export/pdf")
def export_pdf():
    session_id = request.args.get("session_id")
    if not session_id:
        return jsonify({"error": "session_id is required"}), 400
    session = fetch_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    try:
        pdf_bytes = generate_pdf_report(session["summary"], session["readings"])
    except Exception as exc:
        logger.exception("Failed to generate PDF: %s", exc)
        return jsonify({"error": "PDF generation failed"}), 500

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{session_id}.pdf",
    )
