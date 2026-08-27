from __future__ import annotations

from datetime import datetime
from typing import Any

from backend.config import EMOTIONS

CHALLENGES = [
    {"id": "happy_streak", "title": "Joy Streak", "desc": "Stay happy for 10 consecutive readings", "target": 10, "emotion": "happy", "type": "streak"},
    {"id": "surprise_catch", "title": "Caught Off Guard", "desc": "Get 5 surprise detections in a session", "target": 5, "emotion": "surprise", "type": "count"},
    {"id": "zen_master", "title": "Zen Master", "desc": "Hold neutral expression for 20 readings", "target": 20, "emotion": "neutral", "type": "streak"},
    {"id": "emotion_rainbow", "title": "Emotion Rainbow", "desc": "Trigger all 7 emotions in one session", "target": 7, "emotion": "all", "type": "variety"},
    {"id": "confidence_ace", "title": "Confidence Ace", "desc": "Get 5 readings above 90% confidence", "target": 5, "emotion": "any", "type": "confidence_high"},
    {"id": "face_time", "title": "Face Time", "desc": "Complete 100 total readings", "target": 100, "emotion": "any", "type": "total"},
    {"id": "dual_face", "title": "Two's Company", "desc": "Have 2 faces detected simultaneously", "target": 1, "emotion": "any", "type": "multi_face"},
    {"id": "mood_swing", "title": "Mood Swing", "desc": "Switch emotions 10 times in one session", "target": 10, "emotion": "any", "type": "switches"},
    {"id": "anger_management", "title": "Anger Management", "desc": "Detect angry expression 3 times", "target": 3, "emotion": "angry", "type": "count"},
    {"id": "snapshot_taker", "title": "Snapshot Taker", "desc": "Save 5 snapshots", "target": 5, "emotion": "any", "type": "snapshots"},
    {"id": "session_veteran", "title": "Session Veteran", "desc": "Run a session longer than 5 minutes", "target": 300, "emotion": "any", "type": "duration"},
    {"id": "high_roller", "title": "High Roller", "desc": "Achieve happy + confidence > 95%", "target": 1, "emotion": "happy", "type": "confidence_peak"},
]


def _badge_svg(title: str, accent: str = "#6C63FF") -> str:
    safe = title.replace("&", "&amp;")
    return f"""
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="grad" x1="0%" x2="100%" y1="0%" y2="100%">
      <stop offset="0%" stop-color="{accent}" />
      <stop offset="100%" stop-color="#14141f" />
    </linearGradient>
    <filter id="glow">
      <feGaussianBlur stdDeviation="4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>
  <rect x="10" y="10" width="108" height="108" rx="26" fill="url(#grad)" filter="url(#glow)" />
  <circle cx="64" cy="44" r="18" fill="#fff3" />
  <path d="M44 58h40v10c0 12-10 22-20 22s-20-10-20-22V58z" fill="#fff" opacity="0.96" />
  <text x="64" y="108" font-family="Segoe UI, sans-serif" font-size="12" fill="#ffffff" text-anchor="middle">{safe}</text>
</svg>
""".strip()


class ChallengeEngine:
    def __init__(self) -> None:
        self.challenges = {challenge["id"]: challenge for challenge in CHALLENGES}
        self.progress: dict[str, dict[str, Any]] = {}
        self.snapshot_count = 0
        self.completed_order: list[str] = []
        self.claimed: set[str] = set()
        self.reset()

    def reset(self) -> None:
        self.progress = {
            challenge["id"]: {
                **challenge,
                "progress": 0,
                "completed": False,
                "claimed": False,
            }
            for challenge in CHALLENGES
        }
        self.snapshot_count = 0
        self.completed_order = []
        self.claimed = set()

    def record_snapshot(self, count: int = 1) -> None:
        self.snapshot_count += count

    def _complete_if_needed(self, challenge_id: str, progress: int) -> bool:
        item = self.progress[challenge_id]
        item["progress"] = min(progress, item["target"])
        if not item["completed"] and item["progress"] >= item["target"]:
            item["completed"] = True
            self.completed_order.append(challenge_id)
            return True
        return False

    def check(self, readings: list[dict[str, Any]], session_stats: dict[str, Any]) -> list[str]:
        completed_now: list[str] = []
        if not readings:
            return completed_now

        unique_emotions = {reading["emotion"] for reading in readings if reading["emotion"] in EMOTIONS}
        for challenge in CHALLENGES:
            challenge_id = challenge["id"]
            challenge_type = challenge["type"]
            emotion = challenge["emotion"]

            if challenge_type == "streak":
                streak = 0
                for reading in reversed(readings):
                    if reading["emotion"] == emotion:
                        streak += 1
                    else:
                        break
                if self._complete_if_needed(challenge_id, streak):
                    completed_now.append(challenge_id)

            elif challenge_type == "count":
                count = sum(1 for reading in readings if reading["emotion"] == emotion)
                if self._complete_if_needed(challenge_id, count):
                    completed_now.append(challenge_id)

            elif challenge_type == "variety":
                if self._complete_if_needed(challenge_id, len(unique_emotions)):
                    completed_now.append(challenge_id)

            elif challenge_type == "confidence_high":
                count = sum(1 for reading in readings if float(reading["confidence"]) > 0.90)
                if self._complete_if_needed(challenge_id, count):
                    completed_now.append(challenge_id)

            elif challenge_type == "total":
                if self._complete_if_needed(challenge_id, len(readings)):
                    completed_now.append(challenge_id)

            elif challenge_type == "multi_face":
                count = 1 if any(int(reading.get("face_count", 1)) >= 2 for reading in readings) else 0
                if self._complete_if_needed(challenge_id, count):
                    completed_now.append(challenge_id)

            elif challenge_type == "switches":
                if self._complete_if_needed(challenge_id, int(session_stats.get("emotion_switches", 0))):
                    completed_now.append(challenge_id)

            elif challenge_type == "snapshots":
                if self._complete_if_needed(challenge_id, self.snapshot_count):
                    completed_now.append(challenge_id)

            elif challenge_type == "duration":
                if self._complete_if_needed(challenge_id, int(session_stats.get("session_duration_seconds", 0))):
                    completed_now.append(challenge_id)

            elif challenge_type == "confidence_peak":
                peak = 1 if any(
                    reading["emotion"] == emotion and float(reading["confidence"]) > 0.95
                    for reading in readings
                ) else 0
                if self._complete_if_needed(challenge_id, peak):
                    completed_now.append(challenge_id)

        return completed_now

    def get_progress(self) -> dict[str, dict[str, Any]]:
        return self.progress

    def claim_badge(self, challenge_id: str) -> dict[str, Any]:
        if challenge_id not in self.progress:
            raise KeyError("Unknown challenge")
        item = self.progress[challenge_id]
        if not item["completed"]:
            raise ValueError("Challenge not completed yet")

        item["claimed"] = True
        self.claimed.add(challenge_id)
        accent = {
            "happy": "#FFD700",
            "sad": "#6699CC",
            "angry": "#FF4444",
            "surprise": "#FF9900",
            "fear": "#9966CC",
            "disgust": "#66BB66",
            "neutral": "#AAAAAA",
            "any": "#6C63FF",
            "all": "#6C63FF",
        }.get(item["emotion"], "#6C63FF")
        return {
            "id": challenge_id,
            "title": item["title"],
            "description": item["desc"],
            "svg_data": _badge_svg(item["title"], accent),
            "claimed_at": datetime.utcnow().isoformat(),
        }


challenge_engine = ChallengeEngine()
