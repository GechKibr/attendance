import os
from typing import Sequence

import cv2
import numpy as np

from app.core.config import settings

# Paths to your OpenCV model files (.onnx)
MODEL_DIR = os.path.join(os.path.dirname(__file__), "../ml_models")
DETECTOR_PATH = os.path.join(MODEL_DIR, "face_detection_yunet_2023mar.onnx")
RECOGNIZER_PATH = os.path.join(MODEL_DIR, "face_recognition_sface_2021dec.onnx")

MATCH_THRESHOLD = 0.363

class FaceRecognitionService:
    def __init__(self):
        # Initialize YuNet detector with explicit model path and arguments
        self.detector = cv2.FaceDetectorYN.create(
            model=DETECTOR_PATH,
            config="",
            input_size=[320, 320],
            score_threshold=0.6,
            nms_threshold=0.3,
            top_k=5000,
        )
        
        # Initialize SFace recognizer
        self.recognizer = cv2.FaceRecognizerSF.create(
            model=RECOGNIZER_PATH,
            config=""
        )

    def is_ready(self) -> bool:
        return self.detector is not None and self.recognizer is not None

    def _process_image(
        self, image_bytes: np.ndarray, *, require_single_face: bool = False
    ) -> tuple[np.ndarray | None, np.ndarray | None, str]:
        img = cv2.imdecode(image_bytes, cv2.IMREAD_COLOR)
        if img is None:
            return None, None, "no_face"

        h, w, _ = img.shape
        self.detector.setInputSize([w, h])
        _, faces = self.detector.detect(img)
        if faces is None or len(faces) == 0:
            return None, None, "no_face"
        if require_single_face and len(faces) != 1:
            return None, None, "multiple_faces"

        # YuNet returns faces ordered by confidence. Select the largest face
        # for scans, as specified by the attendance workflow.
        face = max(faces, key=lambda item: float(item[2] * item[3]))
        x, y, width, height = (int(value) for value in face[:4])
        face_region = img[
            max(y, 0) : min(y + height, h),
            max(x, 0) : min(x + width, w),
        ]
        if (
            require_single_face
            and face_region.size
            and cv2.Laplacian(face_region, cv2.CV_64F).var()
            < settings.blur_threshold
        ):
            return None, None, "blurry"
        aligned_face = self.recognizer.alignCrop(img, face)
        feature = self.recognizer.feature(aligned_face)
        return feature.flatten().astype(np.float32), face, "success"

    def get_embedding_from_photos(self, photo_bytes_list: Sequence[bytes]) -> bytes:
        embeddings: list[np.ndarray] = []
        for photo_bytes in photo_bytes_list:
            np_arr = np.frombuffer(photo_bytes, np.uint8)
            emb, _, status = self._process_image(
                np_arr, require_single_face=True
            )
            if status == "success" and emb is not None:
                embeddings.append(emb)

        if len(embeddings) < 3:
            raise ValueError(
                f"Only {len(embeddings)} of {len(photo_bytes_list)} photos "
                "contain exactly one clear face. At least 3 are required."
            )

        avg_embedding = np.mean(embeddings, axis=0).astype(np.float32)
        return avg_embedding.tobytes()

    def match_embedding(
        self,
        embedding: np.ndarray,
        stored_templates: Sequence[tuple[int, bytes]],
    ) -> tuple[int | None, float, str]:
        best_match_id: int | None = None
        best_score = -1.0
        for employee_id, embedding_bytes in stored_templates:
            stored_embedding = np.frombuffer(embedding_bytes, dtype=np.float32)
            if stored_embedding.shape != embedding.shape:
                continue
            score = self.recognizer.match(
                embedding,
                stored_embedding,
                cv2.FaceRecognizerSF_FR_COSINE,
            )
            if score > best_score:
                best_match_id = employee_id
                best_score = float(score)

        if best_score >= MATCH_THRESHOLD:
            return best_match_id, best_score, "matched"
        return None, best_score, "unmatched"

    def identify_face(
        self,
        photo_bytes: bytes,
        stored_templates: Sequence[tuple[int, bytes]],
    ) -> tuple[int | None, float, str]:
        np_arr = np.frombuffer(photo_bytes, np.uint8)
        target_emb, _, status = self._process_image(np_arr)
        
        if status != "success" or target_emb is None:
            return None, 0.0, "no_face"

        return self.match_embedding(target_emb, stored_templates)
face_service = FaceRecognitionService()

 

    