"""Optional AI routes. The offline checker remains independent of this router."""

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session, select

from app.ai.demo_chat import answer_demo_question
from app.ai.client import (
    ai_unavailable_reason,
    assert_ai_available,
    extract_from_audio,
    extract_from_text,
)
from app.db import get_session
from app.dependencies import get_current_user
from app.models import ChatTurn, OfficeRecord, Scholarship, User
from app.schemas import ChatRequest, ExtractRequest

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _checked_extraction(
    session: Session,
    college_id: str,
    extracted: dict[str, object],
) -> dict[str, object]:
    scholarship_code = extracted.get("scholarship_code")
    if not isinstance(scholarship_code, str) or not scholarship_code.strip():
        return {**extracted, "office": None, "status": {"fee": "unknown", "deadline": "unknown"}}
    scholarship = session.exec(
        select(Scholarship).where(
            Scholarship.college_id == college_id,
            Scholarship.code == scholarship_code,
        )
    ).first()
    if scholarship is None:
        return {
            **extracted,
            "office": None,
            "status": {"fee": "unknown", "deadline": "unknown"},
            "warning": "Scholarship code was not found in this college.",
        }
    latest = session.exec(
        select(OfficeRecord)
        .where(OfficeRecord.scholarship_id == scholarship.id)
        .order_by(OfficeRecord.version.desc())
    ).first()
    if latest is None:
        return {**extracted, "office": None, "status": {"fee": "unknown", "deadline": "unknown"}}
    fee = extracted.get("fee")
    deadline = extracted.get("deadline")
    try:
        extracted_deadline = date.fromisoformat(deadline) if isinstance(deadline, str) else None
    except ValueError:
        extracted_deadline = None
    return {
        **extracted,
        "office": {
            "version": latest.version,
            "fee": latest.fee,
            "deadline": latest.deadline.isoformat(),
        },
        "status": {
            "fee": "unknown" if fee is None else "correct" if fee == latest.fee else "incorrect",
            "deadline": (
                "unknown"
                if deadline is None
                else "correct"
                if extracted_deadline == latest.deadline
                else "incorrect"
            ),
        },
    }


@router.post("/chat")
def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    session_id = payload.session_id or str(uuid4())
    reply = answer_demo_question(user.role, payload.message)
    tools_used = ["hardcoded-demo"]
    turn = ChatTurn(
        college_id=user.college_id,
        user_id=user.id,
        session_id=session_id,
        user_text=payload.message,
        reply_text=reply,
        tools_used=tools_used,
    )
    session.add(turn)
    session.commit()
    return {"session_id": session_id, "reply": reply, "tools_used": tools_used}


@router.get("/chat/{session_id}")
def chat_history(
    session_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    turns = session.exec(
        select(ChatTurn)
        .where(
            ChatTurn.college_id == user.college_id,
            ChatTurn.user_id == user.id,
            ChatTurn.session_id == session_id,
        )
        .order_by(ChatTurn.created_at)
    ).all()
    return [
        {
            "user_text": turn.user_text,
            "reply_text": turn.reply_text,
            "tools_used": turn.tools_used,
            "created_at": turn.created_at,
        }
        for turn in turns
    ]


@router.get("/status")
def ai_status(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    reason = ai_unavailable_reason(session, user.college_id)
    return {"available": reason is None, "reason": reason}


@router.post("/extract")
def extract_text(
    payload: ExtractRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    assert_ai_available(session, user.college_id)
    return _checked_extraction(session, user.college_id, extract_from_text(payload.text))


@router.post("/voice")
async def extract_voice(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    assert_ai_available(session, user.college_id)
    if file.content_type not in {"audio/wav", "audio/x-wav"}:
        raise HTTPException(status_code=415, detail="Upload a WAV audio recording.")
    audio = await file.read(10 * 1024 * 1024 + 1)
    if len(audio) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio must be 10 MB or smaller.")
    if len(audio) < 12 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid WAV recording.")
    import io
    import wave

    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            if wav.getframerate() != 16000 or wav.getnchannels() != 1:
                raise HTTPException(status_code=415, detail="Audio must be mono WAV at 16 kHz.")
    except wave.Error as error:
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid WAV recording.") from error
    return _checked_extraction(session, user.college_id, extract_from_audio(audio))
