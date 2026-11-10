from __future__ import annotations

from pathlib import Path
from threading import RLock
from typing import Sequence

import cv2
import numpy as np

from app.core.config import settings


# app/ml_models/
MODEL_DIR = Path(__file__).resolve().parents[1] / "ml_models"

DETECTOR_PATH = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
RECOGNIZER_PATH = MODEL_DIR / "face_recognition_sface_2021dec.onnx"

# Keep your existing threshold until you have evaluated it.
MATCH_THRESHOLD = 0.363

# SFace normally produces a 128-dimensional feature vector.
EMBEDDING_SIZE = 128

MIN_ENROLLMENT_PHOTOS = 3


class FaceRecognitionService:
    def __init__(self) -> None:
        self._lock = RLock()
        self.detector = None
        self.recognizer = None

    def initialize(self) -> None:
        """Load the face detection and recognition models."""

        with self._lock:
            if self.is_ready():
                return

            if not DETECTOR_PATH.is_file():
                raise FileNotFoundError(
                    f"YuNet model not found: {DETECTOR_PATH}"
                )

            if not RECOGNIZER_PATH.is_file():
                raise FileNotFoundError(
                    f"SFace model not found: {RECOGNIZER_PATH}"
                )

            detector = cv2.FaceDetectorYN.create(
                model=str(DETECTOR_PATH),
                config="",
                input_size=(320, 320),
                score_threshold=0.6,
                nms_threshold=0.3,
                top_k=5000,
            )
            recognizer = cv2.FaceRecognizerSF.create(
                model=str(RECOGNIZER_PATH),
                config="",
            )

            self.detector = detector
            self.recognizer = recognizer

    def close(self) -> None:
        """Release model references and associated native resources."""

        with self._lock:
            self.detector = None
            self.recognizer = None

    def is_ready(self) -> bool:
        return self.detector is not None and self.recognizer is not None

    @staticmethod
    def _normalize_embedding(embedding: np.ndarray) -> np.ndarray | None:
        """Validate and L2-normalize an embedding."""

        embedding = np.asarray(embedding, dtype=np.float32).reshape(-1)

        if embedding.size != EMBEDDING_SIZE:
            return None

        if not np.all(np.isfinite(embedding)):
            return None

        norm = float(np.linalg.norm(embedding))

        if norm <= 1e-12:
            return None

        return np.ascontiguousarray(embedding / norm, dtype=np.float32)

    def _process_image(
        self,
        image_bytes: np.ndarray,
        *,
        require_single_face: bool = False,
    ) -> tuple[np.ndarray | None, np.ndarray | None, str]:
        """
        Decode an image, detect a face and extract its SFace embedding.

        Returns:
            (embedding, detected_face, status)
        """

        if not self.is_ready():
            return None, None, "model_not_ready"

        if image_bytes is None or image_bytes.size == 0:
            return None, None, "invalid_image"

        img = cv2.imdecode(image_bytes, cv2.IMREAD_COLOR)

        if img is None or img.size == 0:
            return None, None, "invalid_image"

        height, width = img.shape[:2]

        # The detector's input size is mutable, so protect it during use.
        with self._lock:
            self.detector.setInputSize((width, height))
            _, faces = self.detector.detect(img)

            if faces is None or len(faces) == 0:
                return None, None, "no_face"

            if require_single_face and len(faces) != 1:
                return None, None, "multiple_faces"

            # Preserve your original behavior: use the largest face.
            face = max(
                faces,
                key=lambda item: float(item[2] * item[3]),
            )

            x, y, face_width, face_height = (
                int(value) for value in face[:4]
            )

            x1 = max(x, 0)
            y1 = max(y, 0)
            x2 = min(x + face_width, width)
            y2 = min(y + face_height, height)

            face_region = img[y1:y2, x1:x2]

            if face_region.size == 0:
                return None, None, "invalid_face_region"

            if require_single_face:
                blur_score = cv2.Laplacian(
                    face_region,
                    cv2.CV_64F,
                ).var()

                if blur_score < settings.blur_threshold:
                    return None, None, "blurry"

            aligned_face = self.recognizer.alignCrop(img, face)

            if aligned_face is None or aligned_face.size == 0:
                return None, None, "alignment_failed"

            feature = self.recognizer.feature(aligned_face)

            if feature is None:
                return None, None, "embedding_failed"

            embedding = self._normalize_embedding(feature)

            if embedding is None:
                return None, None, "invalid_embedding"

            return embedding, face, "success"

    def get_embedding_from_photos(
        self,
        photo_bytes_list: Sequence[bytes],
    ) -> bytes:
        """Create one normalized template from multiple enrollment photos."""

        if len(photo_bytes_list) < MIN_ENROLLMENT_PHOTOS:
            raise ValueError(
                f"At least {MIN_ENROLLMENT_PHOTOS} photos are required."
            )

        embeddings: list[np.ndarray] = []
        failures: dict[str, int] = {}

        for photo_bytes in photo_bytes_list:
            if not photo_bytes:
                failures["invalid_image"] = (
                    failures.get("invalid_image", 0) + 1
                )
                continue

            image_array = np.frombuffer(photo_bytes, dtype=np.uint8)

            embedding, _, status = self._process_image(
                image_array,
                require_single_face=True,
            )

            if status == "success" and embedding is not None:
                embeddings.append(embedding)
            else:
                failures[status] = failures.get(status, 0) + 1

        if len(embeddings) < MIN_ENROLLMENT_PHOTOS:
            raise ValueError(
                f"Only {len(embeddings)} photos were accepted. "
                f"At least {MIN_ENROLLMENT_PHOTOS} clear, "
                f"single-face photos are required. "
                f"Rejected photos: {failures}"
            )

        # Average the normalized feature vectors.
        average_embedding = np.mean(
            np.stack(embeddings),
            axis=0,
        )

        # Normalize again after averaging.
        final_embedding = self._normalize_embedding(average_embedding)

        if final_embedding is None:
            raise ValueError("Could not create a valid face template.")

        return final_embedding.tobytes()

    def match_embedding(
        self,
        embedding: np.ndarray,
        stored_templates: Sequence[tuple[int, bytes]],
    ) -> tuple[int | None, float, str]:
        """Compare a query embedding against stored employee templates."""

        if not self.is_ready():
            return None, 0.0, "model_not_ready"

        query_embedding = self._normalize_embedding(embedding)

        if query_embedding is None:
            return None, 0.0, "invalid_embedding"

        if not stored_templates:
            return None, 0.0, "no_templates"

        best_match_id: int | None = None
        best_score = -1.0

        for employee_id, embedding_bytes in stored_templates:
            if not embedding_bytes:
                continue

            stored_embedding = np.frombuffer(
                embedding_bytes,
                dtype=np.float32,
            )

            stored_embedding = self._normalize_embedding(
                stored_embedding
            )

            if stored_embedding is None:
                continue

            with self._lock:
                score = self.recognizer.match(
                    query_embedding.reshape(1, -1),
                    stored_embedding.reshape(1, -1),
                    cv2.FaceRecognizerSF_FR_COSINE,
                )

            score = float(score)

            if not np.isfinite(score):
                continue

            if score > best_score:
                best_match_id = employee_id
                best_score = score

        if best_match_id is None:
            return None, 0.0, "no_valid_templates"

        if best_score >= MATCH_THRESHOLD:
            return best_match_id, best_score, "matched"

        return None, best_score, "unmatched"

    def identify_face(
        self,
        photo_bytes: bytes,
        stored_templates: Sequence[tuple[int, bytes]],
    ) -> tuple[int | None, float, str]:
        """Detect a face in a scan image and identify the best match."""

        if not photo_bytes:
            return None, 0.0, "invalid_image"

        image_array = np.frombuffer(photo_bytes, dtype=np.uint8)

        embedding, _, status = self._process_image(
            image_array,
            require_single_face=False,
        )

        if status != "success" or embedding is None:
            return None, 0.0, status

        return self.match_embedding(
            embedding,
            stored_templates,
        )


# Initialize once at application startup and reuse the service.
face_service = FaceRecognitionService()