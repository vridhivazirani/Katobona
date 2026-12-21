import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.providers import get_ai_status
from app.ai.rag import retrieve_textbook_context
from app.ai.sensei import run_sensei_turn
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models.ai import AIConversation
from app.models.progress import StudySession
from app.models.user import User, UserPreference
from app.schemas.common import SenseiChatRequest


router = APIRouter(prefix="/sensei", tags=["AI Sensei & RAG"])
_settings = get_settings()


@router.get("/status")
def sensei_status(current_user: User = Depends(get_current_user)):
    return get_ai_status()


@router.get("/retrieve")
def retrieve_textbook_passages(
    q: str = Query(min_length=1, max_length=500),
    lesson_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=5, ge=1, le=12),
    verified_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    chunks = retrieve_textbook_context(db, q, lesson_id=lesson_id, limit=limit, verified_only=verified_only)
    return {
        "query": q,
        "results": [
            {
                "chunk_id": c.chunk_id,
                "lesson_id": c.lesson_id,
                "lesson_number": c.lesson_number,
                "lesson_title": c.lesson_title,
                "heading": c.heading,
                "snippet": c.snippet,
                "japanese_text": c.japanese_text,
                "book_page": c.book_page_label,
                "pdf_page": c.pdf_page_number,
                "verification_status": c.verification_status,
                "content_origin": c.content_origin,
                "similarity": c.similarity,
            }
            for c in chunks
        ],
    }


@router.post("/chat")
@limiter.limit(f"{_settings.AI_RATE_LIMIT_PER_MINUTE}/minute")
async def chat_with_sensei(
    request: Request,
    payload: SenseiChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    conv, reply_msg, citations = await run_sensei_turn(
        db,
        user_id=current_user.id,
        mode=payload.mode,
        user_message=payload.message,
        lesson_id=payload.lesson_id,
        conversation_id=payload.conversation_id,
        prefs=prefs,
    )
    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=payload.lesson_id,
        activity_type="ai_sensei",
        duration_seconds=60,
        items_reviewed=1,
        summary=f"AI Sensei ({payload.mode})",
    ))
    db.commit()
    return {
        "conversation_id": str(conv.id),
        "mode": conv.mode,
        "title": conv.title,
        "message": {
            "id": str(reply_msg.id),
            "role": reply_msg.role,
            "content": reply_msg.content,
            "provider_used": reply_msg.provider_used,
            "structured_payload": reply_msg.structured_payload,
            "citations": citations,
            "created_at": reply_msg.created_at.isoformat(),
        },
        "ai_status": get_ai_status(),
    }


@router.get("/conversations")
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = db.scalars(
        select(AIConversation)
        .where(AIConversation.user_id == current_user.id)
        .order_by(AIConversation.updated_at.desc())
        .limit(30)
    ).all()
    return {
        "conversations": [
            {
                "id": str(c.id),
                "mode": c.mode,
                "lesson_id": str(c.lesson_id) if c.lesson_id else None,
                "title": c.title,
                "message_count": len(c.messages),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in convs
        ]
    }


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(AIConversation, conversation_id)
    if not conv or conv.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {
        "id": str(conv.id),
        "mode": conv.mode,
        "lesson_id": str(conv.lesson_id) if conv.lesson_id else None,
        "title": conv.title,
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "provider_used": m.provider_used,
                "structured_payload": m.structured_payload,
                "citations": m.citations or [],
                "created_at": m.created_at.isoformat(),
            }
            for m in conv.messages
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(AIConversation, conversation_id)
    if not conv or conv.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"status": "deleted"}
