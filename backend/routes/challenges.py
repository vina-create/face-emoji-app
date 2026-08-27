from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.challenge_engine import challenge_engine
from backend.trend_tracker import trend_tracker
from utils.history_store import fetch_badges, save_badge_claim

challenges_bp = Blueprint("challenges", __name__)


@challenges_bp.get("/challenges")
def get_challenges():
    return jsonify(
        {
            "challenges": list(challenge_engine.get_progress().values()),
            "earned_badges": fetch_badges(),
            "session_badges": fetch_badges(trend_tracker.current_session_id) if trend_tracker.current_session_id else [],
        }
    )


@challenges_bp.post("/challenges/claim")
def claim_challenge():
    payload = request.get_json(silent=True) or {}
    challenge_id = payload.get("challenge_id")
    if not challenge_id:
        return jsonify({"error": "challenge_id is required"}), 400

    try:
        badge = challenge_engine.claim_badge(challenge_id)
        save_badge_claim(
            badge["id"],
            badge["title"],
            badge["description"],
            badge["svg_data"],
            trend_tracker.current_session_id,
            badge["claimed_at"],
        )
        return jsonify(badge)
    except KeyError:
        return jsonify({"error": "Unknown challenge"}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
