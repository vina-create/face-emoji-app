from __future__ import annotations

import base64
import ctypes
import importlib
import os
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.config import ALLOW_MULTI_FACE, EMOTIONS, MAX_FACES, MODEL_BACKEND, MODELS_DIR
from utils.logger import get_logger

logger = get_logger("emotion_engine")

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception as exc:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore
    logger.warning("OpenCV import failed: %s", exc)

DeepFace = None  # type: ignore
FER = None  # type: ignore


class EmotionEngine:
    def __init__(self) -> None:
        self.face_cascade = None
        self.fer_detector = None
        self._deepface = None
        self._deepface_import_attempted = False
        self._fer_import_attempted = False
        self._warmup_lock = threading.Lock()
        self._warmup_in_progress = False
        self._warmup_started_at: str | None = None
        self._warmup_completed_at: str | None = None
        self._warmup_error: str | None = None
        self._fer_ready = False
        self._deepface_ready = False
        runtime_root = Path(os.getenv("FACE_EMOJI_RUNTIME_DIR", os.getenv("LOCALAPPDATA") or os.getenv("TEMP") or str(Path.home())))
        self.runtime_asset_dir = (runtime_root / "face-emoji-runtime").resolve()
        self._load()

    def _load(self) -> None:
        self.face_cascade = self._ensure_face_cascade(force=True)

    def get_status(self) -> dict[str, Any]:
        face_ready = False
        try:
            face_ready = self.face_cascade is not None and not self.face_cascade.empty()
        except Exception:
            face_ready = self.face_cascade is not None

        return {
            "warmup_in_progress": self._warmup_in_progress,
            "warmup_started_at": self._warmup_started_at,
            "warmup_completed_at": self._warmup_completed_at,
            "warmup_error": self._warmup_error,
            "face_detection_ready": face_ready,
            "emotion_model_ready": bool(self._fer_ready or self._deepface_ready),
            "fer_ready": self._fer_ready,
            "deepface_ready": self._deepface_ready,
        }

    def warmup(self, include_deepface: bool = False) -> dict[str, Any]:
        with self._warmup_lock:
            if self._warmup_in_progress:
                return self.get_status()
            self._warmup_in_progress = True
            self._warmup_started_at = datetime.utcnow().isoformat()
            self._warmup_error = None

        try:
            self._ensure_face_cascade(force=not bool(self.face_cascade))

            if cv2 is not None and np is not None:
                dummy = np.zeros((240, 240, 3), dtype=np.uint8)
                detector = self._ensure_fer_detector()
                if detector is not None:
                    try:
                        rgb = cv2.cvtColor(dummy, cv2.COLOR_BGR2RGB)
                        detector.detect_emotions(rgb)
                        self._fer_ready = True
                    except Exception as exc:
                        logger.warning("FER warmup inference failed: %s", exc)

                if include_deepface:
                    deepface = self._ensure_deepface()
                    if deepface is not None:
                        try:
                            self._deepface_scores(dummy)
                            self._deepface_ready = True
                        except Exception as exc:
                            logger.warning("DeepFace warmup failed: %s", exc)
        except Exception as exc:
            self._warmup_error = str(exc)
            logger.exception("Emotion engine warmup failed: %s", exc)
        finally:
            self._warmup_in_progress = False
            self._warmup_completed_at = datetime.utcnow().isoformat()

        return self.get_status()

    def start_async_warmup(self, include_deepface: bool = False) -> dict[str, Any]:
        status = self.get_status()
        if status["warmup_in_progress"] or status["emotion_model_ready"]:
            return status

        def _runner() -> None:
            try:
                self.warmup(include_deepface=include_deepface)
            except Exception as exc:
                logger.exception("Async warmup runner failed: %s", exc)

        thread = threading.Thread(target=_runner, name="face-emoji-warmup", daemon=True)
        thread.start()
        return self.get_status()

    def _ensure_runtime_dir(self) -> Path:
        self.runtime_asset_dir.mkdir(parents=True, exist_ok=True)
        return self.runtime_asset_dir

    @staticmethod
    def _is_ascii_path(path: Path) -> bool:
        try:
            str(path).encode("ascii")
            return True
        except UnicodeEncodeError:
            return False

    def _native_safe_path(self, path: Path) -> Path:
        if not path.exists():
            return path
        if self._is_ascii_path(path) or os.name != "nt":
            return path
        try:
            buffer = ctypes.create_unicode_buffer(4096)
            result = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
            if result:
                short_path = Path(buffer.value)
                if short_path.exists():
                    return short_path
        except Exception as exc:
            logger.warning("Could not resolve short path for %s: %s", path, exc)
        return path

    def _stage_runtime_asset(self, source: Path, relative_target: str) -> Path | None:
        try:
            if not source.exists():
                return None
            safe_source = self._native_safe_path(source)
            if self._is_ascii_path(safe_source):
                return safe_source
            target = self._ensure_runtime_dir() / relative_target
            target.parent.mkdir(parents=True, exist_ok=True)
            needs_copy = not target.exists()
            if not needs_copy:
                try:
                    needs_copy = source.stat().st_size != target.stat().st_size
                except OSError:
                    needs_copy = True
            if needs_copy:
                shutil.copy2(source, target)
            return self._native_safe_path(target)
        except Exception as exc:
            logger.warning("Failed to stage runtime asset %s -> %s: %s", source, relative_target, exc)
            return None

    def _prepare_fer_assets(self, fer_module) -> dict[str, Path]:
        assets: dict[str, Path] = {}
        try:
            fer_dir = Path(fer_module.__file__).resolve().parent
            data_dir = fer_dir / "data"
        except Exception as exc:
            logger.warning("Could not resolve FER data directory: %s", exc)
            return assets

        asset_map = {
            "cascade": data_dir / "haarcascade_frontalface_default.xml",
            "tflite": data_dir / "emotion_model_quantized.tflite",
            "hdf5": data_dir / "emotion_model.hdf5",
        }
        for key, source in asset_map.items():
            staged = self._stage_runtime_asset(source, f"fer/{source.name}")
            if staged is not None:
                assets[key] = staged
        return assets

    def _cascade_candidates(self) -> list[Path]:
        candidates: list[Path] = []
        staged_from_cv2 = None
        if cv2 is not None:
            try:
                source = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
                staged_from_cv2 = self._stage_runtime_asset(source, "opencv/haarcascade_frontalface_default.xml")
                if staged_from_cv2 is not None:
                    candidates.append(staged_from_cv2)
                candidates.append(source)
            except Exception as exc:
                logger.warning("Could not resolve OpenCV Haar cascade path: %s", exc)
        candidates.extend(
            [
                self._stage_runtime_asset(Path(MODELS_DIR) / "haarcascade_frontalface_default.xml", "models/haarcascade_frontalface_default.xml"),
                Path(MODELS_DIR) / "haarcascade_frontalface_default.xml",
                Path(__file__).resolve().parent.parent / "models" / "haarcascade_frontalface_default.xml",
            ]
        )

        unique: list[Path] = []
        seen: set[str] = set()
        for candidate in candidates:
            if candidate is None:
                continue
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)
            unique.append(candidate)
        return unique

    def _ensure_face_cascade(self, force: bool = False):
        if cv2 is None:
            return None

        if not force and self.face_cascade is not None:
            try:
                if not self.face_cascade.empty():
                    return self.face_cascade
            except Exception:
                pass

        for candidate in self._cascade_candidates():
            try:
                if not candidate.exists():
                    continue
                cascade = cv2.CascadeClassifier(str(candidate))
                if cascade.empty():
                    logger.warning("Haar cascade loaded empty from %s", candidate)
                    continue
                self.face_cascade = cascade
                return cascade
            except Exception as exc:
                logger.exception("Failed to load Haar cascade from %s: %s", candidate, exc)

        self.face_cascade = None
        return None

    def _ensure_deepface(self):
        if self._deepface_import_attempted:
            return self._deepface
        self._deepface_import_attempted = True
        try:
            module = importlib.import_module("deepface")
            self._deepface = getattr(module, "DeepFace", None)
        except Exception as exc:
            logger.warning("DeepFace import failed: %s", exc)
            self._deepface = None
        return self._deepface

    def _ensure_fer_detector(self):
        if self._fer_import_attempted:
            return self.fer_detector
        self._fer_import_attempted = True

        fer_class = None
        fer_module = None
        try:
            fer_module = importlib.import_module("fer")
            fer_class = getattr(fer_module, "FER", None)
        except Exception:
            fer_class = None
        if fer_class is None:
            try:
                fer_module = importlib.import_module("fer.fer")
                fer_class = getattr(fer_module, "FER", None)
            except Exception as exc:
                logger.warning("FER import failed: %s", exc)
                fer_class = None

        if fer_class is not None and fer_module is not None:
            try:
                assets = self._prepare_fer_assets(fer_module)
                cascade_file = str(assets.get("cascade")) if assets.get("cascade") else None
                original_resource_filename = None
                pkg_resources_module = getattr(fer_module, "pkg_resources", None)

                if pkg_resources_module is not None:
                    original_resource_filename = pkg_resources_module.resource_filename

                    def _resource_filename(package: str, resource: str):
                        if package == "fer":
                            if resource == "data/emotion_model_quantized.tflite" and assets.get("tflite"):
                                return str(assets["tflite"])
                            if resource == "data/emotion_model.hdf5" and assets.get("hdf5"):
                                return str(assets["hdf5"])
                            if resource == "data/haarcascade_frontalface_default.xml" and assets.get("cascade"):
                                return str(assets["cascade"])
                        return original_resource_filename(package, resource)

                    pkg_resources_module.resource_filename = _resource_filename

                try:
                    self.fer_detector = fer_class(cascade_file=cascade_file, mtcnn=False, use_tflite=True)
                except Exception as first_exc:
                    logger.warning("FER TFLite initialization failed, retrying with HDF5: %s", first_exc)
                    self.fer_detector = fer_class(cascade_file=cascade_file, mtcnn=False, use_tflite=False)
                finally:
                    if pkg_resources_module is not None and original_resource_filename is not None:
                        pkg_resources_module.resource_filename = original_resource_filename
            except Exception as exc:
                logger.exception("Failed to initialize FER fallback: %s", exc)
                self.fer_detector = None
        return self.fer_detector

    @staticmethod
    def _decode_image(frame_data: str):
        if cv2 is None or np is None:
            return None
        try:
            payload = frame_data.split(",", 1)[1] if "," in frame_data else frame_data
            buffer = base64.b64decode(payload)
            np_array = np.frombuffer(buffer, dtype=np.uint8)
            return cv2.imdecode(np_array, cv2.IMREAD_COLOR)
        except Exception as exc:
            logger.exception("Failed to decode frame payload: %s", exc)
            return None

    @staticmethod
    def _normalize_scores(scores: dict[str, Any] | None) -> dict[str, float]:
        normalized = {emotion: 0.0 for emotion in EMOTIONS}
        if not scores:
            normalized["neutral"] = 1.0
            return normalized

        total = 0.0
        for emotion in EMOTIONS:
            score = float(scores.get(emotion, 0.0) or 0.0)
            if score > 1:
                score /= 100.0
            score = max(0.0, min(score, 1.0))
            normalized[emotion] = score
            total += score
        if total <= 0:
            normalized["neutral"] = 1.0
            return normalized
        return {emotion: value / total for emotion, value in normalized.items()}

    @staticmethod
    def _dominant(scores: dict[str, float]) -> tuple[str, float]:
        emotion = max(scores, key=scores.get)
        return emotion, float(scores[emotion])

    def _deepface_scores(self, face_roi) -> dict[str, float]:
        deepface = self._ensure_deepface()
        if deepface is None:
            raise ImportError("DeepFace not installed")
        result = deepface.analyze(
            face_roi,
            actions=["emotion"],
            enforce_detection=False,
            detector_backend=MODEL_BACKEND,
            silent=True,
        )
        if isinstance(result, list):
            result = result[0]
        return self._normalize_scores(result.get("emotion", {}))

    def _fer_results(self, frame) -> list[dict[str, Any]]:
        detector = self._ensure_fer_detector()
        if detector is None or cv2 is None:
            return []
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return detector.detect_emotions(rgb) or []
        except Exception as exc:
            logger.exception("FER detection failed: %s", exc)
            return []

    def _detect_faces(self, gray) -> list[tuple[int, int, int, int]]:
        if cv2 is None:
            return []

        cascade = self._ensure_face_cascade()
        if cascade is None:
            logger.warning("No Haar cascade available; falling back to FER-only face detection")
            return []

        prepared_frames = [gray]
        try:
            prepared_frames.append(cv2.equalizeHist(gray))
        except Exception as exc:
            logger.warning("Could not equalize grayscale frame: %s", exc)

        parameter_sets = [
            {"scaleFactor": 1.1, "minNeighbors": 5, "minSize": (48, 48)},
            {"scaleFactor": 1.08, "minNeighbors": 4, "minSize": (36, 36)},
            {"scaleFactor": 1.05, "minNeighbors": 3, "minSize": (28, 28)},
        ]

        for candidate_frame in prepared_frames:
            for params in parameter_sets:
                try:
                    detections = cascade.detectMultiScale(candidate_frame, **params)
                except Exception as exc:
                    logger.warning("Face detection failed with current cascade; retrying reload: %s", exc)
                    cascade = self._ensure_face_cascade(force=True)
                    if cascade is None:
                        return []
                    try:
                        detections = cascade.detectMultiScale(candidate_frame, **params)
                    except Exception as retry_exc:
                        logger.exception("Face detection failed after cascade reload: %s", retry_exc)
                        continue

                if detections is not None and len(detections) > 0:
                    return [tuple(int(value) for value in detection) for detection in detections]

        return []

    @staticmethod
    def _match_fer_scores(
        bbox: tuple[int, int, int, int],
        fer_results: list[dict[str, Any]],
    ) -> dict[str, float] | None:
        x, y, w, h = bbox
        best = None
        best_iou = -1.0
        for item in fer_results:
            fx, fy, fw, fh = item.get("box", [0, 0, 0, 0])
            overlap_x = max(0, min(x + w, fx + fw) - max(x, fx))
            overlap_y = max(0, min(y + h, fy + fh) - max(y, fy))
            intersection = overlap_x * overlap_y
            union = (w * h) + (fw * fh) - intersection or 1
            iou = intersection / union
            if iou > best_iou:
                best_iou = iou
                best = item
        if best:
            return EmotionEngine._normalize_scores(best.get("emotions", {}))
        return None

    def _faces_from_fer_results(self, fer_results: list[dict[str, Any]], timestamp: str) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        limit = MAX_FACES if ALLOW_MULTI_FACE else 1

        for item in fer_results[:limit]:
            box = item.get("box") or [0, 0, 0, 0]
            if len(box) != 4:
                continue

            try:
                x, y, w, h = [int(max(0, value)) for value in box]
            except Exception:
                continue

            if w <= 0 or h <= 0:
                continue

            scores = self._normalize_scores(item.get("emotions", {}))
            dominant_emotion, confidence = self._dominant(scores)
            results.append(
                {
                    "bbox": {"x": x, "y": y, "w": w, "h": h},
                    "dominant_emotion": dominant_emotion,
                    "confidence_scores": {emotion: float(scores.get(emotion, 0.0)) for emotion in EMOTIONS},
                    "confidence": float(confidence),
                    "timestamp": timestamp,
                }
            )

        return results

    def analyze(self, frame_data: str) -> list[dict[str, Any]]:
        if not self._warmup_in_progress and not (self._fer_ready or self._deepface_ready):
            self.start_async_warmup(include_deepface=False)

        frame = self._decode_image(frame_data)
        if frame is None or cv2 is None:
            return []

        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        except Exception as exc:
            logger.exception("Failed to prepare frame for face detection: %s", exc)
            return []

        timestamp = datetime.utcnow().isoformat()
        detections = self._detect_faces(gray)
        fer_results: list[dict[str, Any]] = []

        if not detections:
            if self._fer_ready:
                fer_results = self._fer_results(frame)
            if fer_results:
                return self._faces_from_fer_results(fer_results, timestamp)
            return []

        faces = detections[: MAX_FACES if ALLOW_MULTI_FACE else 1]
        results: list[dict[str, Any]] = []
        deepface_available = self._deepface_ready and self._deepface is not None

        for (x, y, w, h) in faces:
            pad_x = int(w * 0.1)
            pad_y = int(h * 0.15)
            x1 = max(0, x - pad_x)
            y1 = max(0, y - pad_y)
            x2 = min(frame.shape[1], x + w + pad_x)
            y2 = min(frame.shape[0], y + h + pad_y)

            scores = None
            if deepface_available:
                try:
                    roi = frame[y1:y2, x1:x2]
                    scores = self._deepface_scores(roi)
                except Exception as exc:
                    logger.exception("DeepFace failed; using FER fallback: %s", exc)
                    deepface_available = False

            if not scores and self._fer_ready:
                if not fer_results:
                    fer_results = self._fer_results(frame)
                scores = self._match_fer_scores((x, y, w, h), fer_results) or self._normalize_scores({"neutral": 1.0})

            if not scores:
                scores = self._normalize_scores({"neutral": 1.0})

            dominant_emotion, confidence = self._dominant(scores)
            results.append(
                {
                    "bbox": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
                    "dominant_emotion": dominant_emotion,
                    "confidence_scores": {emotion: float(scores.get(emotion, 0.0)) for emotion in EMOTIONS},
                    "confidence": float(confidence),
                    "timestamp": timestamp,
                }
            )
        return results


emotion_engine = EmotionEngine()
