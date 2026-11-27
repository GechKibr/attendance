import uuid
from datetime import date, timedelta
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import (
    require_permission,
)  
from app.core.deps import get_db  
from app.models.certificate import EXPIRING_SOON_DAYS, Certificate
from app.models.employee import Employee  
from app.schemas.certificate import CertificateOut, CertificateUpdate

router = APIRouter(prefix="/certificates", tags=["certificates"])

STORAGE_ROOT = Path("storage/certificates")  # keep OUTSIDE any publicly served folder
MAX_BYTES = 5 * 1024 * 1024
ALLOWED = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}
MAGIC = {
    b"%PDF": "application/pdf",
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG": "image/png",
}


def _sniff(head: bytes) -> str | None:
    for magic, mime in MAGIC.items():
        if head.startswith(magic):
            return mime
    return None


def _get_or_404(db: Session, certificate_id: int) -> Certificate:
    certificate = db.get(Certificate, certificate_id)
    if not certificate:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Certificate not found")
    return certificate


@router.get("", response_model=list[CertificateOut])
def list_certificates(
    employee_id: int | None = None,
    status_filter: str | None = Query(
        default=None, pattern="^(valid|expiring|expired)$"
    ),
    db: Session = Depends(get_db),
    user=Depends(require_permission("certificate","read")),
):
    query = select(Certificate).order_by(
        Certificate.expiry_date.is_(None), Certificate.expiry_date
    )
    if employee_id:
        query = query.where(Certificate.employee_id == employee_id)
    today = date.today()
    soon = today + timedelta(days=EXPIRING_SOON_DAYS)
    if status_filter == "expired":
        query = query.where(Certificate.expiry_date < today)
    elif status_filter == "expiring":
        query = query.where(
            Certificate.expiry_date >= today, Certificate.expiry_date <= soon
        )
    elif status_filter == "valid":
        query = query.where(
            (Certificate.expiry_date.is_(None)) | (Certificate.expiry_date > soon)
        )
    return db.scalars(query).all()


@router.post("", response_model=CertificateOut, status_code=status.HTTP_201_CREATED)
async def create_certificate(
    employee_id: int = Form(...),
    title: str = Form(..., min_length=1, max_length=200),
    issue_date: date = Form(...),
    expiry_date: date | None = Form(None),
    category: str | None = Form(None, max_length=60),
    issuer: str | None = Form(None, max_length=200),
    certificate_number: str | None = Form(None, max_length=100),
    notes: str | None = Form(None, max_length=500),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(require_permission("certificate","manage")),
):
    if not db.get(Employee, employee_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found")
    if expiry_date and expiry_date < issue_date:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "expiry_date cannot be before issue_date",
        )

    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File must be 5 MB or smaller"
        )
    # Trust the file's real bytes, not the client-supplied content type or extension
    mime = _sniff(content[:8])
    if mime not in ALLOWED:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Only PDF, JPG or PNG files are allowed",
        )

    folder = STORAGE_ROOT / str(employee_id)
    folder.mkdir(parents=True, exist_ok=True)
    stored = folder / f"{uuid.uuid4().hex}{ALLOWED[mime]}"
    stored.write_bytes(content)

    certificate = Certificate(
        employee_id=employee_id,
        title=title.strip(),
        category=category,
        issuer=issuer,
        certificate_number=certificate_number,
        issue_date=issue_date,
        expiry_date=expiry_date,
        notes=notes,
        file_path=str(stored),
        file_name=Path(file.filename or "certificate").name[:255],
        content_type=mime,
        file_size=len(content),
        uploaded_by=getattr(user, "id", None),
    )
    db.add(certificate)
    try:
        db.commit()
    except Exception:
        db.rollback()
        stored.unlink(missing_ok=True)  # don't leave orphan files behind
        raise
    db.refresh(certificate)
    return certificate


@router.get("/{certificate_id}", response_model=CertificateOut)
def get_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_permission("certificate","read")),
):
    return _get_or_404(db, certificate_id)


@router.get("/{certificate_id}/file")
def download_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_permission("certificate","read")),
):
    certificate = _get_or_404(db, certificate_id)
    path = Path(certificate.file_path)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Stored file is missing")
    return FileResponse(
        path, media_type=certificate.content_type, filename=certificate.file_name
    )


@router.patch("/{certificate_id}", response_model=CertificateOut)
def update_certificate(
    certificate_id: int,
    payload: CertificateUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_permission("certificate","manage")),
):
    certificate = _get_or_404(db, certificate_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(certificate, key, value)
    if certificate.expiry_date and certificate.expiry_date < certificate.issue_date:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "expiry_date cannot be before issue_date",
        )
    db.commit()
    db.refresh(certificate)
    return certificate


@router.delete("/{certificate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_permission("certificate","manage")),
):
    certificate = _get_or_404(db, certificate_id)
    path = Path(certificate.file_path)
    db.delete(certificate)
    db.commit()
    path.unlink(missing_ok=True)
