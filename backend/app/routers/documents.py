"""College-scoped document storage and AI indexing for admins."""

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlmodel import Session, select

from app.ai.client import (
    ai_unavailable_reason,
    extract_from_document,
    upload_file,
)
from app.config import settings
from app.db import get_session
from app.dependencies import require_admin
from app.models import Document, OfficeRecord, Scholarship, User

router = APIRouter(prefix="/api/documents", tags=["documents"])
ALLOWED_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".txt": ("text/plain", None),
}


def _document_payload(document: Document, scholarship_code: str) -> dict[str, object]:
    return {
        "id": document.id,
        "scholarship_code": scholarship_code,
        "filename": document.filename,
        "mime": document.mime,
        "warning": document.warning,
        "expires_at": document.expires_at,
        "created_at": document.created_at,
    }


def _compare_fields(
    session: Session,
    scholarship: Scholarship,
    extracted: dict[str, object],
) -> str | None:
    extracted_code = extracted.get("scholarship_code")
    if extracted_code and extracted_code != scholarship.code:
        return "Document warning: extracted scholarship code differs from the selected scholarship."
    record = session.exec(
        select(OfficeRecord)
        .where(OfficeRecord.scholarship_id == scholarship.id)
        .order_by(OfficeRecord.version.desc())
    ).first()
    if record is None:
        return "Document processed, but no office record is available for comparison."
    differences: list[str] = []
    fee = extracted.get("fee")
    deadline = extracted.get("deadline")
    if fee is None or deadline is None:
        return "Could not extract both fee and deadline from the document."
    if fee != record.fee:
        differences.append("fee differs")
    if deadline != record.deadline.isoformat():
        differences.append("deadline differs")
    return f"Document warning: {', '.join(differences)} from office record v{record.version}." if differences else None


@router.get("")
def list_documents(
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    records = session.exec(
        select(Document, Scholarship)
        .join(Scholarship, Scholarship.id == Document.scholarship_id)
        .where(
            Document.college_id == admin.college_id,
            Scholarship.college_id == admin.college_id,
        )
        .order_by(Document.created_at.desc())
    ).all()
    return [_document_payload(document, scholarship.code) for document, scholarship in records]


@router.post("", status_code=201)
async def upload_document(
    scholarship_id: str = Form(...),
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    scholarship = session.exec(
        select(Scholarship).where(
            Scholarship.id == scholarship_id,
            Scholarship.college_id == admin.college_id,
        )
    ).first()
    if scholarship is None:
        raise HTTPException(status_code=404, detail="The scholarship was not found.")
    suffix = Path(file.filename or "").suffix.lower()
    file_type = ALLOWED_TYPES.get(suffix)
    if file_type is None or file.content_type != file_type[0]:
        raise HTTPException(status_code=415, detail="Upload a PDF, PNG, JPG, or TXT file.")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File must be {settings.max_upload_mb} MB or smaller.")
    signature = file_type[1]
    if signature and not content.startswith(signature):
        raise HTTPException(status_code=415, detail="The file contents do not match the selected file type.")
    if suffix == ".txt":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise HTTPException(status_code=415, detail="Text documents must use UTF-8 encoding.") from error

    document_id = str(uuid4())
    generated_name = f"{document_id}{suffix}"
    stored_path = settings.upload_path / generated_name
    stored_path.parent.mkdir(parents=True, exist_ok=True)
    stored_path.write_bytes(content)
    document = Document(
        id=document_id,
        college_id=admin.college_id,
        scholarship_id=scholarship.id,
        filename=Path(file.filename or generated_name).name,
        path=str(stored_path),
        mime=file_type[0],
    )
    session.add(document)
    session.commit()

    reason = ai_unavailable_reason(session, admin.college_id)
    if reason:
        document.warning = f"Saved locally. AI document check skipped: {reason}"
        session.add(document)
        session.commit()
        return _document_payload(document, scholarship.code)

    try:
        uri, name, expires_at = upload_file(stored_path)
        document.file_uri = uri
        document.file_name = name
        document.expires_at = expires_at
        extracted = extract_from_document(document)
        document.warning = _compare_fields(session, scholarship, extracted)
        session.add(document)
        session.commit()
    except HTTPException as error:
        document.warning = f"Saved locally. {error.detail}"
        session.add(document)
        session.commit()
        raise
    return _document_payload(document, scholarship.code)
