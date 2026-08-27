from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _to_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
MODELS_DIR = BASE_DIR / "models"
DB_PATH = Path(os.getenv("FACE_EMOJI_DB_PATH", str(BASE_DIR / "face_emoji.db"))).expanduser()
DB_FALLBACK_PATHS = [
    Path(os.getenv("TEMP", str(BASE_DIR))) / "face-emoji-app" / "face_emoji.db",
    Path(os.getenv("LOCALAPPDATA", os.getenv("TEMP", str(BASE_DIR)))) / "face-emoji-app" / "face_emoji.db",
    Path.home() / ".face-emoji-app" / "face_emoji.db",
]

CAMERA_FPS = int(os.getenv("CAMERA_FPS", "5"))
FRAME_INTERVAL_MS = 200
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.40"))
DOMINANT_WINDOW = 10
HISTORY_LIMIT = 300
SNAPSHOT_DIR = "../snapshots"
EXPORT_DIR = "../exports"
LOG_DIR = "../logs"
MODEL_BACKEND = "opencv"
ALLOW_MULTI_FACE = _to_bool(os.getenv("ALLOW_MULTI_FACE"), True)
CHALLENGE_CHECK_INTERVAL = 5
STREAK_RESET_SECONDS = 30
THEMES = ["dark", "light", "neon", "pastel"]
EMOTIONS = ["happy", "sad", "angry", "surprise", "fear", "disgust", "neutral"]

SNAPSHOT_PATH = (BACKEND_DIR / SNAPSHOT_DIR).resolve()
EXPORT_PATH = (BACKEND_DIR / EXPORT_DIR).resolve()
LOG_PATH = (BACKEND_DIR / LOG_DIR).resolve()

SECRET_KEY = os.getenv("SECRET_KEY", "face-emoji-secret-2024")
PORT = int(os.getenv("PORT", "5000"))
FLASK_ENV = os.getenv("FLASK_ENV", "development")
SESSION_PIN = os.getenv("SESSION_PIN")
MAX_FACES = 5
