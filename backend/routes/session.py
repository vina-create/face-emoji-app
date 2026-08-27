from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from uuid import uuid4

from flask import Blueprint, jsonify, request

from backend.challenge_engine import challenge_engine
from backend.trend_tracker import trend_tracker
from utils.history_store import clear_session, fetch_badges, fetch_snapshots, fetch_session, list_sessions, save_session

session_bp = Blueprint("session", __name__)


def _now() -> str:
    return datetime.utcnow().isoformat()


@session_bp.post("/session/start")
def start_session():
    session_id = str(uuid4())
    started_at = _now()
    trend_tracker.start_session(session_id, started_at)
    challenge_engine.reset()
    return jsonify({"session_id": session_id, "started_at": started_at})


@session_bp.post("/session/end")
def end_session():
    payload = request.get_json(silent=True) or {}
    session_id = payload.get("session_id") or trend_tracker.current_session_id
    if not session_id:
        return jsonify({"error": "No active session"}), 400

    summary = trend_tracker.get_session_summary()
    summary["session_id"] = session_id
    summary["ended_at"] = _now()
    summary["badges"] = fetch_badges(session_id)
    save_session(session_id, summary.get("started_at") or _now(), summary["ended_at"], summary)
    return jsonify(summary)


@session_bp.get("/sessions")
def get_sessions():
    return jsonify(list_sessions())


@session_bp.get("/sessions/<session_id>")
def get_session(session_id: str):
    session = fetch_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    return jsonify(session)


@session_bp.delete("/sessions/<session_id>")
def delete_session(session_id: str):
    clear_session(session_id)
    return jsonify({"deleted": True, "session_id": session_id})


@session_bp.get("/analytics/overview")
def analytics_overview():
    sessions = list_sessions(limit=250)

    durations = []
    dominant_counter = Counter()
    weekly_counter: dict[str, Counter] = defaultdict(Counter)
    timeline = []

    for session in sessions:
        summary = session.get("summary", {})
        dominant = summary.get("dominant_emotion", "neutral")
        dominant_counter[dominant] += 1
        durations.append(summary.get("session_duration_seconds", 0))
        day_key = (session.get("started_at") or "")[:10]
        for emotion, value in summary.get("distribution", {}).items():
            weekly_counter[day_key][emotion] += value
        timeline.append(
            {
                "session_id": session["id"],
                "started_at": session.get("started_at"),
                "dominant_emotion": dominant,
                "total_readings": summary.get("total_readings", 0),
            }
        )

    weekly_distribution = [
        {
            "date": date_key,
            "distribution": dict(counter),
        }
        for date_key, counter in sorted(weekly_counter.items())
    ]

    timeline = sorted(timeline, key=lambda item: item.get("started_at") or "", reverse=True)[:120]
    timeline.reverse()

    return jsonify(
        {
            "total_sessions": len(sessions),
            "all_time_most_common_emotion": dominant_counter.most_common(1)[0][0] if dominant_counter else "neutral",
            "average_session_duration": (sum(durations) / len(durations)) if durations else 0,
            "weekly_distribution": weekly_distribution,
            "timeline": timeline,
        }
    )


@session_bp.get("/analytics/assets")
def analytics_assets():
    return jsonify(
        {
            "snapshots": fetch_snapshots(limit=24),
            "badges": fetch_badges(),
        }
    )
