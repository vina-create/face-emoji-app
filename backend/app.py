from __future__ import annotations

import os
import threading
import warnings

os.environ.setdefault("EVENTLET_NO_GREENDNS", "yes")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

warnings.filterwarnings("ignore", category=DeprecationWarning)

import eventlet

eventlet.monkey_patch(thread=False)

import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO

from backend.config import EXPORT_PATH, FLASK_ENV, FRONTEND_DIR, LOG_PATH, MODELS_DIR, PORT, SECRET_KEY, SNAPSHOT_PATH
from backend.routes import register_blueprints
from utils.history_store import init_db
from utils.logger import get_logger

logger = get_logger("app")
socketio = SocketIO(async_mode="eventlet", cors_allowed_origins="*")


def _bootstrap_directories() -> None:
    for directory in [SNAPSHOT_PATH, LOG_PATH, EXPORT_PATH, MODELS_DIR]:
        Path(directory).mkdir(parents=True, exist_ok=True)

    try:
        import cv2  # type: ignore

        source = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        target = Path(MODELS_DIR) / "haarcascade_frontalface_default.xml"
        if source.exists() and not target.exists():
            shutil.copy2(source, target)
    except Exception as exc:
        logger.warning("Could not mirror Haar cascade into models directory: %s", exc)


def _handle_frame_event(data):
    from backend.websocket_handler import handle_frame

    handle_frame(data)


def _start_background_analysis_warmup() -> None:
    def _runner() -> None:
        try:
            from backend.websocket_handler import start_analysis_warmup

            start_analysis_warmup()
        except Exception as exc:
            logger.warning("Background analysis warmup did not start: %s", exc)

    threading.Thread(target=_runner, name="analysis-warmup-bootstrap", daemon=True).start()


def create_app() -> Flask:
    _bootstrap_directories()
    init_db()

    app = Flask(__name__, static_folder=None)
    app.config["SECRET_KEY"] = SECRET_KEY
    CORS(app)
    socketio.init_app(app)
    register_blueprints(app)
    socketio.on_event("frame", _handle_frame_event)
    _start_background_analysis_warmup()

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/pages/<path:filename>")
    def frontend_pages(filename: str):
        return send_from_directory(FRONTEND_DIR / "pages", filename)

    @app.get("/js/<path:filename>")
    def frontend_js(filename: str):
        return send_from_directory(FRONTEND_DIR / "js", filename)

    @app.get("/css/<path:filename>")
    def frontend_css(filename: str):
        return send_from_directory(FRONTEND_DIR / "css", filename)

    @app.get("/assets/<path:filename>")
    def frontend_assets(filename: str):
        return send_from_directory(FRONTEND_DIR / "assets", filename)

    @app.get("/snapshots/<path:filename>")
    def snapshots(filename: str):
        download = request.args.get("download", "").strip().lower() in {"1", "true", "yes"}
        return send_from_directory(
            SNAPSHOT_PATH,
            filename,
            as_attachment=download,
            download_name=Path(filename).name if download else None,
        )

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "environment": FLASK_ENV})

    return app


app = create_app()


if __name__ == "__main__":
    logger.info("FaceEmoji AI server running at http://localhost:%s", PORT)
    socketio.run(
        app,
        host="0.0.0.0",
        port=PORT,
        debug=FLASK_ENV == "development",
        use_reloader=False,
    )
