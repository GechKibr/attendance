"""Face quality and head-pose estimation from YuNet output (no extra model needed).

YuNet returns one row per face (15 values):
    [x, y, w, h,  rx, ry,  lx, ly,  nx, ny,  rmx, rmy,  lmx, lmy,  score]
i.e. box, then landmarks: right eye, left eye, nose tip, right mouth corner, left mouth corner
("right/left" are the SUBJECT's, so the right eye has the smaller x in a normal, un-mirrored frame).

All thresholds below are STARTING values. Verify them with your own camera: look at the
`quality_score` / `blur_score` columns of scan_logs and adjust.
"""

from dataclasses import dataclass, field

import cv2
import numpy as np

# hard limits -> an "issue" is reported and the frame is not used
MIN_FACE_WIDTH_PX = 80  # face box width in the ORIGINAL image
MIN_BRIGHTNESS = 45  # mean gray level of the face crop (0-255)
MAX_BRIGHTNESS = 215
MAX_ABS_YAW = 0.45  # beyond this the face is too turned for SFace

# pose labels (image-space: "right" = nose displaced toward the right of the image)
YAW_LABEL_THRESHOLD = 0.20
PITCH_FRONT_RANGE = (
    0.45,
    0.85,
)  # nose position between eye line (0) and mouth line (1)
PITCH_FRONT_CENTER = 0.65


@dataclass(frozen=True)
class QualityReport:
    score: float
    pose: str | None
    yaw: float
    pitch: float
    blur_score: float
    brightness: float
    issues: list[str] = field(default_factory=list)


def blur_score(face_region: np.ndarray) -> float:
    """Variance of the Laplacian on the face crop (same measure as your original code)."""
    return float(cv2.Laplacian(face_region, cv2.CV_64F).var())


def brightness(face_region: np.ndarray) -> float:
    gray = (
        cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
        if face_region.ndim == 3
        else face_region
    )
    return float(gray.mean())


def pose_from_landmarks(face: np.ndarray) -> tuple[float, float, str | None]:
    """Returns (yaw_ratio, pitch_ratio, label). label is None if landmarks are unusable.

    yaw   = (nose_x - eye_mid_x) / inter_eye_distance      ~0 when frontal
    pitch = (nose_y - eye_mid_y) / (mouth_mid_y - eye_mid_y)  ~0.65 when frontal; lower = looking up
    """
    if len(face) < 14:
        return 0.0, PITCH_FRONT_CENTER, None
    rx, ry, lx, ly, nx, ny = (float(v) for v in face[4:10])
    _rmx, rmy, _lmx, lmy = (float(v) for v in face[10:14])
    inter_eye = lx - rx
    eye_mid_x, eye_mid_y = (rx + lx) / 2, (ry + ly) / 2
    mouth_mid_y = (rmy + lmy) / 2
    eye_to_mouth = mouth_mid_y - eye_mid_y
    if inter_eye <= 1e-6 or eye_to_mouth <= 1e-6:
        return 0.0, PITCH_FRONT_CENTER, None

    yaw = (nx - eye_mid_x) / inter_eye
    pitch = (ny - eye_mid_y) / eye_to_mouth

    if yaw > YAW_LABEL_THRESHOLD:
        label = "right"
    elif yaw < -YAW_LABEL_THRESHOLD:
        label = "left"
    elif pitch < PITCH_FRONT_RANGE[0]:
        label = "up"
    elif pitch > PITCH_FRONT_RANGE[1]:
        label = "down"
    else:
        label = "front"
    return yaw, pitch, label


def assess(
    face: np.ndarray,
    face_region: np.ndarray,
    face_width_px: float,
    blur_threshold: float,
) -> QualityReport:
    """Combine detection confidence, size, sharpness and frontality into one 0-1 score."""
    det_score = float(face[14]) if len(face) > 14 else 0.0
    yaw, pitch, pose = pose_from_landmarks(face)
    blur = blur_score(face_region)
    bright = brightness(face_region)

    issues: list[str] = []
    if pose is None:
        issues.append("bad_landmarks")
    if blur < blur_threshold:
        issues.append("blurry")
    if face_width_px < MIN_FACE_WIDTH_PX:
        issues.append("face_too_small")
    if bright < MIN_BRIGHTNESS:
        issues.append("too_dark")
    elif bright > MAX_BRIGHTNESS:
        issues.append("too_bright")
    if abs(yaw) > MAX_ABS_YAW:
        issues.append("off_angle")

    size = float(np.clip(face_width_px / 160.0, 0.0, 1.0))
    sharp = float(np.clip(blur / (2.0 * max(blur_threshold, 1e-6)), 0.0, 1.0))
    off = max(abs(yaw) / 0.5, abs(pitch - PITCH_FRONT_CENTER) / 0.4)
    frontal = 1.0 - float(np.clip(off, 0.0, 1.0))
    score = (
        0.35 * float(np.clip(det_score, 0, 1))
        + 0.25 * size
        + 0.25 * sharp
        + 0.15 * frontal
    )

    return QualityReport(
        round(score, 4),
        pose,
        round(yaw, 4),
        round(pitch, 4),
        round(blur, 2),
        round(bright, 1),
        issues,
    )
