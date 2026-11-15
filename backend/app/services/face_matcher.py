"""In-memory template matcher.

All ACTIVE templates of ACTIVE employees (same model name/version, 128-d) are held in one
float32 matrix. Vectors are L2-normalized, so cosine similarity == dot product and matching
a scan against hundreds of employees is a single matrix-vector product.

Call matcher.load(db) at startup and after ANY template change (enrollment approval,
template deletion, consent withdrawal, employee deactivation).
"""

from dataclasses import dataclass
from datetime import datetime
from threading import RLock

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.models.employee import Employee
from app.models.face_template import FaceTemplate
from app.services.face_recognition import EMBEDDING_SIZE, FaceRecognitionService


@dataclass(frozen=True)
class MatchResult:
    status: str  # matched | unmatched | ambiguous | no_templates | invalid_embedding
    employee_id: int | None  # set only when status == "matched"
    best_score: float  # best score over all employees (even if unmatched)
    best_employee_id: int | None  # employee owning best_score
    second_best_score: float | None  # best score among OTHER employees
    template_id: int | None = None  # the template that produced best_score


class TemplateMatcher:
    def __init__(self) -> None:
        self._lock = RLock()
        self._matrix = np.empty((0, EMBEDDING_SIZE), dtype=np.float32)
        self._template_ids = np.empty(0, dtype=np.int64)
        self._employee_ids = np.empty(0, dtype=np.int64)
        self.loaded_at: datetime | None = None

    # ------------------------------------------------------------------ loading
    def load(self, db: Session) -> int:
        """Rebuild the matrix from the database. Returns the number of templates loaded."""
        rows = db.execute(
            select(FaceTemplate.id, FaceTemplate.employee_id, FaceTemplate.embedding)
            .join(Employee, Employee.id == FaceTemplate.employee_id)
            .where(
                FaceTemplate.is_active.is_(True),
                Employee.active.is_(True),
                FaceTemplate.model_name == settings.face_model_name,
                FaceTemplate.model_version == settings.face_model_version,
                FaceTemplate.embedding_dim == EMBEDDING_SIZE,
            )
        ).all()

        vectors, tids, eids = [], [], []
        for tid, eid, blob in rows:
            vec = FaceRecognitionService.normalize_embedding(
                np.frombuffer(blob, dtype=np.float32)
            )
            if vec is not None:
                vectors.append(vec)
                tids.append(tid)
                eids.append(eid)

        matrix = (
            np.vstack(vectors)
            if vectors
            else np.empty((0, EMBEDDING_SIZE), dtype=np.float32)
        )
        with self._lock:  # swap atomically
            self._matrix = np.ascontiguousarray(matrix, dtype=np.float32)
            self._template_ids = np.asarray(tids, dtype=np.int64)
            self._employee_ids = np.asarray(eids, dtype=np.int64)
            self.loaded_at = utcnow()
        return len(vectors)

    @property
    def template_count(self) -> int:
        return int(self._matrix.shape[0])

    @property
    def employee_count(self) -> int:
        return int(np.unique(self._employee_ids).size)

    # ------------------------------------------------------------------ matching
    def match(
        self, embedding: np.ndarray, threshold: float, margin: float
    ) -> MatchResult:
        """Best employee = highest score over that employee's templates.

        matched   : best >= threshold AND (no runner-up OR best - runner_up >= margin)
        ambiguous : best >= threshold but a different employee is within `margin`
        unmatched : best < threshold
        """
        query = FaceRecognitionService.normalize_embedding(embedding)
        if query is None:
            return MatchResult("invalid_embedding", None, 0.0, None, None)

        with self._lock:
            matrix, tids, eids = self._matrix, self._template_ids, self._employee_ids
        if matrix.shape[0] == 0:
            return MatchResult("no_templates", None, 0.0, None, None)

        scores = matrix @ query  # cosine similarity per template
        emp_unique, inverse = np.unique(eids, return_inverse=True)
        per_emp = np.full(emp_unique.size, -np.inf, dtype=np.float32)
        np.maximum.at(per_emp, inverse, scores)  # best score per employee

        order = np.argsort(per_emp)[::-1]
        best_idx = int(order[0])
        best_score = float(per_emp[best_idx])
        best_emp = int(emp_unique[best_idx])
        second = float(per_emp[order[1]]) if order.size > 1 else None
        best_template = int(
            tids[np.flatnonzero((eids == best_emp) & (scores == best_score))[0]]
        )

        if best_score < threshold:
            return MatchResult(
                "unmatched", None, best_score, best_emp, second, best_template
            )
        if second is not None and (best_score - second) < margin:
            return MatchResult(
                "ambiguous", None, best_score, best_emp, second, best_template
            )
        return MatchResult(
            "matched", best_emp, best_score, best_emp, second, best_template
        )


matcher = TemplateMatcher()
