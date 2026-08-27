from __future__ import annotations

from collections import Counter
import time
from typing import Any

from flask_socketio import emit

from backend.challenge_engine import challenge_engine
from backend.emoji_mapper import get_chat_reaction, get_color, get_confidence_label, get_emoji, get_full_map
from backend.mood_music import get_track
from backend.trend_tracker import trend_tracker
from utils.history_store import save_reading, save_snapshot_record
from utils.logger import get_logger
from utils.snapshot_saver import save_base64_snapshot

logger = get_logger("websocket_handler")


def _get_emotion_engine():
    from backend.emotion_engine import emotion_engine

    return emotion_engine


def start_analysis_warmup() -> dict[str, Any]:
    try:
        return _get_emotion_engine().start_async_warmup(include_deepface=False)
    except Exception as exc:
        logger.exception("Failed to start analysis warmup: %s", exc)
        return {"warmup_in_progress": False, "warmup_error": str(exc), "face_detection_ready": False, "emotion_model_ready": False}


def get_analysis_status() -> dict[str, Any]:
    try:
        return _get_emotion_engine().get_status()
    except Exception as exc:
        logger.exception("Failed to fetch analysis status: %s", exc)
        return {"warmup_in_progress": False, "warmup_error": str(exc), "face_detection_ready": False, "emotion_model_ready": False}


def _dominant_frame_emotion(faces: list[dict[str, Any]]) -> tuple[str, float]:
    if not faces:
        return trend_tracker.get_dominant_last_n(), 0.0
    strongest = max(faces, key=lambda face: float(face.get("confidence", 0)))
    return strongest["dominant_emotion"], float(strongest["confidence"])


def process_frame_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    frame = payload.get("frame")
    session_id = payload.get("session_id") or trend_tracker.current_session_id
    if not frame:
        return {"error": "frame is required"}, 400

    started_at = time.perf_counter()
    try:
        emotion_engine = _get_emotion_engine()
        previous = trend_tracker.get_trend_data(1)
        previous_emotion = previous[-1]["emotion"] if previous else None
        analyzed_faces = emotion_engine.analyze(frame)
        dominant, confidence = _dominant_frame_emotion(analyzed_faces)
        trend_tracker.record_detected_expressions([face["dominant_emotion"] for face in analyzed_faces])

        if analyzed_faces:
            timestamp = analyzed_faces[0]["timestamp"]
            reading = trend_tracker.add_reading(dominant, confidence, face_count=len(analyzed_faces), timestamp=timestamp)
            if session_id:
                save_reading(session_id, reading["emotion"], reading["confidence"], reading["face_count"], reading["timestamp"])

        session_stats = trend_tracker.get_session_summary()
        challenges_completed = challenge_engine.check(trend_tracker.get_trend_data(300), session_stats)
        session_expression_counts = trend_tracker.get_detected_expression_counts()
        total_detected_expressions = sum(session_expression_counts.values())

        if challenges_completed:
            try:
                saved = save_base64_snapshot(
                    frame,
                    dominant,
                    session_id=session_id,
                    overlays=analyzed_faces,
                    prefix="badge_unlock",
                )
                if session_id:
                    save_snapshot_record(session_id, saved["filename"], dominant)
                    challenge_engine.record_snapshot()
            except Exception as exc:
                logger.exception("Auto snapshot on badge unlock failed: %s", exc)

        faces = []
        counts = Counter(face["dominant_emotion"] for face in analyzed_faces)
        for index, face in enumerate(analyzed_faces):
            emotion = face["dominant_emotion"]
            mapping = get_full_map(emotion)
            faces.append(
                {
                    "bbox": face["bbox"],
                    "emotion": emotion,
                    "emoji": mapping["emoji"],
                    "confidence": face["confidence"],
                    "confidence_label": get_confidence_label(face["confidence"]),
                    "color": get_color(emotion),
                    "chat_reaction": get_chat_reaction(emotion),
                    "sound": mapping["sound"],
                    "timestamp": face["timestamp"],
                    "face_index": index,
                }
            )

        response = {
            "faces": faces,
            "dominant": dominant,
            "dominant_emoji": get_emoji(dominant),
            "dominant_reaction": get_chat_reaction(dominant),
            "distribution": trend_tracker.get_emotion_distribution(),
            "trend": trend_tracker.get_trend_data(60),
            "streak": trend_tracker.get_streak(dominant),
            "face_count": len(analyzed_faces),
            "challenges_completed": challenges_completed,
            "velocity": trend_tracker.get_emotion_velocity(),
            "mood_of_the_hour": trend_tracker.get_mood_of_the_hour(),
            "emotion_switches": session_stats.get("emotion_switches", 0),
            "session_summary": session_stats,
            "did_change": bool(previous_emotion and dominant != previous_emotion),
            "confidence": confidence,
            "face_emotion_counts": dict(counts),
            "session_expression_counts": session_expression_counts,
            "total_detected_expressions": total_detected_expressions,
            "most_detected_expression": session_stats.get("most_detected_expression", "neutral"),
            "music_track": get_track(dominant),
            "processing_ms": round((time.perf_counter() - started_at) * 1000, 1),
        }
        return response, 200
    except Exception as exc:  # pragma: no cover
        logger.exception("Frame processing failed: %s", exc)
        return {"error": "frame processing failed"}, 500


def handle_frame(data: dict[str, Any]) -> None:
    result, status_code = process_frame_payload(data)
    emit("result" if status_code == 200 else "error", result)
