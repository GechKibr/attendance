"""OpenCV YuNet (detector) + SFace (recognizer): decode -> detect -> quality -> align -> embedding.

This is your original FaceRecognitionService with these changes:
  * analyze() returns a FaceAnalysis (quality score, head pose, issues) instead of a bare tuple.
  * No averaging of enrollment photos: each good frame becomes its own template, so one odd
    photo cannot blur the identity (see enrollment_service). Matching is done by face_matcher.
  * Scan frames are quality-checked too (blur, size, brightness, angle), not only enrollment.
  * Images are size-limited and large ones are downscaled before detection.
Models: backend/app/ml_models/{face_detection_yunet_2023mar,face_recognition_sface_2021dec}.onnx
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from threading import RLock

import cv2
import numpy as np

from app.core.config import settings
from app.services import face_quality as fq

EMBEDDING_SIZE = 128  # SFace feature length
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_SIDE = 1280  # larger images are downscaled before detection
YUNET_SCORE_THRESHOLD = 0.6
YUNET_NMS_THRESHOLD = 0.3
YUNET_TOP_K = 5000


@dataclass(eq=False)  # identity comparison: numpy arrays can't be compared with ==
class Candidate:
    """One usable enrollment frame (input of enrollment_service.select_best_frames)."""

    embedding: np.ndarray
    quality: float
    pose: str | None = None


@dataclass
class FaceAnalysis:
    # success | model_not_ready | invalid_image | no_face | multiple_faces | invalid_face_region |
    # alignment_failed | embedding_failed | invalid_embedding
    status: str
    embedding: np.ndarray | None = None
    face_count: int = 0
    second_face_ratio: float = 0.0  # area(2nd largest face) / area(largest)
    det_score: float = 0.0
    quality: float = 0.0
    blur_score: float = 0.0
    face_width: float = 0.0
    pose: str | None = None
    yaw: float = 0.0
    pitch: float = 0.0
    issues: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """A face was found, an embedding exists and no quality issue was raised."""
        return self.status == "success" and not self.issues

    @property
    def failure_reason(self) -> str | None:
        if self.status != "success":
            return self.status
        return self.issues[0] if self.issues else None


class FaceRecognitionService:
    def __init__(self) -> None:
        self._lock = RLock()
        self.detector = None
        self.recognizer = None

    # ------------------------------------------------------------------ lifecycle
    def initialize(self) -> None:
        """Load YuNet and SFace once at application startup."""
        with self._lock:
            if self.is_ready():
                return
            detector_path = settings.model_path(settings.face_detector_model)
            recognizer_path = settings.model_path(settings.face_recognizer_model)
            if not detector_path.is_file():
                raise FileNotFoundError(f"YuNet model not found: {detector_path}")
            if not recognizer_path.is_file():
                raise FileNotFoundError(f"SFace model not found: {recognizer_path}")

            self.detector = cv2.FaceDetectorYN.create(
                model=str(detector_path),
                config="",
                input_size=(320, 320),
                score_threshold=YUNET_SCORE_THRESHOLD,
                nms_threshold=YUNET_NMS_THRESHOLD,
                top_k=YUNET_TOP_K,
            )
            self.recognizer = cv2.FaceRecognizerSF.create(
                model=str(recognizer_path), config=""
            )

    def close(self) -> None:
        with self._lock:
            self.detector = None
            self.recognizer = None

    def is_ready(self) -> bool:
        return self.detector is not None and self.recognizer is not None

    @property
    def model_name(self) -> str:
        return settings.face_model_name

    @property
    def model_version(self) -> str:
        return settings.face_model_version

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def normalize_embedding(embedding: np.ndarray) -> np.ndarray | None:
        """Validate and L2-normalize an embedding (None if unusable)."""
        embedding = np.asarray(embedding, dtype=np.float32).reshape(-1)
        if embedding.size != EMBEDDING_SIZE or not np.all(np.isfinite(embedding)):
            return None
        norm = float(np.linalg.norm(embedding))
        if norm <= 1e-12:
            return None
        return np.ascontiguousarray(embedding / norm, dtype=np.float32)

    # ------------------------------------------------------------------ main pipeline
    def analyze(
        self, image_bytes: bytes, *, require_single_face: bool = False
    ) -> FaceAnalysis:
        """Decode an image, find the largest face, assess quality and compute its embedding."""
        if not self.is_ready():
            return FaceAnalysis("model_not_ready")
        if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
            return FaceAnalysis("invalid_image")

        img = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            return FaceAnalysis("invalid_image")

        height, width = img.shape[:2]
        scale = 1.0
        if max(height, width) > MAX_IMAGE_SIDE:
            scale = MAX_IMAGE_SIDE / max(height, width)
            img = cv2.resize(
                img,
                (round(width * scale), round(height * scale)),
                interpolation=cv2.INTER_AREA,
            )
            height, width = img.shape[:2]

        # detector input size is mutable state, so the whole native section is serialized
        with self._lock:
            self.detector.setInputSize((width, height))
            _, faces = self.detector.detect(img)
            if faces is None or len(faces) == 0:
                return FaceAnalysis("no_face")

            count = len(faces)
            if require_single_face and count != 1:
                return FaceAnalysis("multiple_faces", face_count=count)

            areas = sorted((float(f[2] * f[3]) for f in faces), reverse=True)
            second_ratio = (areas[1] / areas[0]) if count > 1 and areas[0] > 0 else 0.0
            face = max(
                faces, key=lambda item: float(item[2] * item[3])
            )  # largest face, as before

            x, y, fw, fh = (int(v) for v in face[:4])
            x1, y1 = max(x, 0), max(y, 0)
            x2, y2 = min(x + fw, width), min(y + fh, height)
            face_region = img[y1:y2, x1:x2]
            if face_region.size == 0:
                return FaceAnalysis("invalid_face_region", face_count=count)

            report = fq.assess(
                face,
                face_region,
                face_width_px=fw / scale,
                blur_threshold=settings.blur_threshold,
            )

            aligned = self.recognizer.alignCrop(img, face)
            if aligned is None or aligned.size == 0:
                return FaceAnalysis("alignment_failed", face_count=count)
            feature = self.recognizer.feature(aligned)
            if feature is None:
                return FaceAnalysis("embedding_failed", face_count=count)

        embedding = self.normalize_embedding(feature)
        if embedding is None:
            return FaceAnalysis("invalid_embedding", face_count=count)

        return FaceAnalysis(
            status="success",
            embedding=embedding,
            face_count=count,
            second_face_ratio=second_ratio,
            det_score=float(face[14]) if len(face) > 14 else 0.0,
            quality=report.score,
            blur_score=report.blur_score,
            face_width=fw / scale,
            pose=report.pose,
            yaw=report.yaw,
            pitch=report.pitch,
            issues=list(report.issues),
        )

    # ------------------------------------------------------------------ enrollment helper
    def candidates_from_photos(
        self, photos: Sequence[bytes]
    ) -> tuple[list[Candidate], dict[str, int]]:
        """Analyze a capture burst. Returns (usable candidates, {reject_reason: count})."""
        candidates: list[Candidate] = []
        rejected: dict[str, int] = {}
        for photo in photos:
            result = self.analyze(photo, require_single_face=True)
            if result.ok:
                candidates.append(
                    Candidate(result.embedding, result.quality, result.pose)
                )
            else:
                reason = result.failure_reason or "unknown"
                rejected[reason] = rejected.get(reason, 0) + 1
        return candidates, rejected


# Initialize once at application startup (lifespan) and reuse.
face_service = FaceRecognitionService()
