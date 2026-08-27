from __future__ import annotations

from urllib.parse import quote

from flask import Blueprint, jsonify, request

from backend.challenge_engine import challenge_engine
from backend.trend_tracker import trend_tracker
from utils.history_store import fetch_snapshots, save_snapshot_record
from utils.logger import get_logger
from utils.snapshot_saver import save_base64_snapshot

analysis_bp = Blueprint("analysis", __name__)
logger = get_logger("routes.analysis")


@analysis_bp.post("/analyze")
def analyze_frame():
    payload = request.get_json(silent=True) or {}
    from backend.websocket_handler import process_frame_payload

    result, status_code = process_frame_payload(payload)
    return jsonify(result), status_code


@analysis_bp.get("/analysis/status")
def analysis_status():
    from backend.websocket_handler import get_analysis_status

    return jsonify(get_analysis_status())


@analysis_bp.post("/analysis/warmup")
def analysis_warmup():
    from backend.websocket_handler import start_analysis_warmup

    return jsonify(start_analysis_warmup()), 202


@analysis_bp.get("/history")
def history():
    try:
        n = int(request.args.get("n", "60"))
    except ValueError:
        n = 60
    return jsonify(trend_tracker.get_trend_data(n=n))


@analysis_bp.post("/snapshot")
def snapshot():
    payload = request.get_json(silent=True) or {}
    frame = payload.get("frame")
    emotion = payload.get("emotion", trend_tracker.get_dominant_last_n())
    session_id = payload.get("session_id") or trend_tracker.current_session_id
    if not frame:
        return jsonify({"error": "frame is required"}), 400

    try:
        saved = save_base64_snapshot(frame, emotion, session_id=session_id, prefix="manual")
        if session_id:
            save_snapshot_record(session_id, saved["filename"], emotion)
        challenge_engine.record_snapshot()
        challenge_engine.check(trend_tracker.get_trend_data(300), trend_tracker.get_session_summary())
        encoded = quote(saved["filename"])
        return jsonify(
            {
                "path": f"/snapshots/{encoded}",
                "download_path": f"/snapshots/{encoded}?download=1",
                "filename": saved["filename"],
            }
        )
    except Exception as exc:
        logger.exception("Snapshot save failed: %s", exc)
        return jsonify({"error": "snapshot save failed"}), 500


@analysis_bp.get("/snapshots")
def list_snapshots():
    session_id = request.args.get("session_id")
    return jsonify(fetch_snapshots(session_id))
