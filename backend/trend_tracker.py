from __future__ import annotations

from collections import Counter, deque
from datetime import datetime
from typing import Any

from backend.config import DOMINANT_WINDOW, EMOTIONS, HISTORY_LIMIT


class TrendTracker:
    def __init__(self) -> None:
        self.history: deque[dict[str, Any]] = deque(maxlen=HISTORY_LIMIT)
        self.detected_expression_counts: Counter[str] = Counter()
        self.current_session_id: str | None = None
        self.current_started_at: str | None = None
        self.last_update_at: str | None = None

    def start_session(self, session_id: str, started_at: str) -> None:
        self.clear()
        self.current_session_id = session_id
        self.current_started_at = started_at
        self.last_update_at = started_at

    def add_reading(
        self,
        emotion: str,
        confidence: float,
        face_count: int = 1,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        reading = {
            "emotion": emotion,
            "confidence": float(confidence),
            "timestamp": timestamp or datetime.utcnow().isoformat(),
            "face_count": int(face_count),
        }
        self.history.append(reading)
        self.last_update_at = reading["timestamp"]
        return reading

    def record_detected_expressions(self, emotions: list[str]) -> dict[str, int]:
        for emotion in emotions:
            if emotion in EMOTIONS:
                self.detected_expression_counts[emotion] += 1
        return self.get_detected_expression_counts()

    def get_detected_expression_counts(self) -> dict[str, int]:
        return {emotion: int(self.detected_expression_counts.get(emotion, 0)) for emotion in EMOTIONS}

    def get_trend_data(self, n: int = 60) -> list[dict[str, Any]]:
        return list(self.history)[-n:]

    def get_dominant_last_n(self, n: int = DOMINANT_WINDOW) -> str:
        recent = list(self.history)[-n:]
        if not recent:
            return "neutral"
        return Counter(entry["emotion"] for entry in recent).most_common(1)[0][0]

    def get_emotion_distribution(self) -> dict[str, float]:
        total = len(self.history)
        if total == 0:
            return {emotion: 0.0 for emotion in EMOTIONS}
        counts = Counter(entry["emotion"] for entry in self.history)
        return {emotion: counts.get(emotion, 0) / total for emotion in EMOTIONS}

    def get_streak(self, emotion: str) -> int:
        streak = 0
        for entry in reversed(self.history):
            if entry["emotion"] == emotion:
                streak += 1
            else:
                break
        return streak

    def get_emotion_velocity(self) -> dict[str, float]:
        if len(self.history) < 2:
            return {emotion: 0.0 for emotion in EMOTIONS}
        window = min(20, len(self.history))
        recent = list(self.history)[-window:]
        midpoint = max(1, window // 2)
        older = recent[:midpoint]
        newer = recent[midpoint:]
        old_counts = Counter(entry["emotion"] for entry in older)
        new_counts = Counter(entry["emotion"] for entry in newer)
        old_total = len(older) or 1
        new_total = len(newer) or 1
        return {
            emotion: round((new_counts.get(emotion, 0) / new_total) - (old_counts.get(emotion, 0) / old_total), 4)
            for emotion in EMOTIONS
        }

    def get_emotion_switches(self) -> int:
        switches = 0
        previous = None
        for entry in self.history:
            current = entry["emotion"]
            if previous is not None and previous != current:
                switches += 1
            previous = current
        return switches

    def get_mood_of_the_hour(self, n: int = 60) -> str:
        return self.get_dominant_last_n(n=n)

    def get_session_summary(self) -> dict[str, Any]:
        distribution = self.get_emotion_distribution()
        detected_counts = self.get_detected_expression_counts()
        most_detected_expression = max(detected_counts, key=detected_counts.get) if any(detected_counts.values()) else "neutral"
        if not self.history:
            return {
                "session_id": self.current_session_id,
                "started_at": self.current_started_at,
                "total_readings": 0,
                "session_duration_seconds": 0.0,
                "dominant_emotion": "neutral",
                "distribution": distribution,
                "peak_confidence": {emotion: 0.0 for emotion in EMOTIONS},
                "emotion_switches": 0,
                "average_confidence": 0.0,
                "mood_of_the_hour": "neutral",
                "detected_expression_counts": detected_counts,
                "total_detected_expressions": 0,
                "most_detected_expression": "neutral",
            }

        started_at = self.current_started_at or self.history[0]["timestamp"]
        ended_at = self.history[-1]["timestamp"]
        duration = max(0.0, (datetime.fromisoformat(ended_at) - datetime.fromisoformat(started_at)).total_seconds())
        peak_confidence = {emotion: 0.0 for emotion in EMOTIONS}
        confidence_sum = 0.0
        for entry in self.history:
            confidence_sum += float(entry["confidence"])
            peak_confidence[entry["emotion"]] = max(peak_confidence[entry["emotion"]], float(entry["confidence"]))

        return {
            "session_id": self.current_session_id,
            "started_at": started_at,
            "ended_at": ended_at,
            "total_readings": len(self.history),
            "session_duration_seconds": duration,
            "dominant_emotion": self.get_dominant_last_n(max(DOMINANT_WINDOW, len(self.history))),
            "distribution": distribution,
            "peak_confidence": peak_confidence,
            "emotion_switches": self.get_emotion_switches(),
            "average_confidence": confidence_sum / len(self.history),
            "mood_of_the_hour": self.get_mood_of_the_hour(),
            "detected_expression_counts": detected_counts,
            "total_detected_expressions": sum(self.detected_expression_counts.values()),
            "most_detected_expression": most_detected_expression,
        }

    def clear(self) -> None:
        self.history.clear()
        self.detected_expression_counts.clear()
        self.current_session_id = None
        self.current_started_at = None
        self.last_update_at = None


trend_tracker = TrendTracker()
