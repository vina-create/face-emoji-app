from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.config import SNAPSHOT_PATH
from utils.logger import get_logger

logger = get_logger("snapshot_saver")

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception as exc:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore
    logger.warning("OpenCV unavailable for snapshots: %s", exc)


def _decode_payload(frame_data: str) -> tuple[bytes, str]:
    if "," in frame_data:
        header, payload = frame_data.split(",", 1)
        extension = "png" if "png" in header.lower() else "jpg"
        return base64.b64decode(payload), extension
    return base64.b64decode(frame_data), "jpg"


def save_base64_snapshot(
    frame_data: str,
    emotion: str,
    session_id: str | None = None,
    overlays: list[dict[str, Any]] | None = None,
    prefix: str = "snapshot",
) -> dict[str, str]:
    Path(SNAPSHOT_PATH).mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    tag = f"{session_id}_" if session_id else ""
    raw_bytes, extension = _decode_payload(frame_data)
    filename = f"{prefix}_{tag}{emotion}_{stamp}.{extension}"
    file_path = Path(SNAPSHOT_PATH) / filename

    if cv2 is not None and np is not None:
        try:
            arr = np.frombuffer(raw_bytes, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if frame is not None:
                cv2.rectangle(frame, (0, 0), (frame.shape[1], 42), (20, 20, 35), -1)
                cv2.putText(
                    frame,
                    f"FaceEmoji AI | {emotion.title()}",
                    (16, 28),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA,
                )
                for overlay in overlays or []:
                    bbox = overlay.get("bbox", {})
                    x, y = int(bbox.get("x", 0)), int(bbox.get("y", 0))
                    w, h = int(bbox.get("w", 0)), int(bbox.get("h", 0))
                    if w > 0 and h > 0:
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (108, 99, 255), 2)
                encode_ext = f".{extension}"
                ok, encoded = cv2.imencode(encode_ext, frame)
                if ok:
                    file_path.write_bytes(encoded.tobytes())
                    return {"path": str(file_path), "filename": filename}
        except Exception as exc:  # pragma: no cover
            logger.exception("Failed to annotate snapshot: %s", exc)

    file_path.write_bytes(raw_bytes)
    return {"path": str(file_path), "filename": filename}
