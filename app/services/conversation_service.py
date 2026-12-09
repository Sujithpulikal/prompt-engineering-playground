from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.database.models import Conversation, utc_now


def create(session: Session, visitor: str, title: str = "New conversation") -> Conversation:
    row = Conversation(id=uuid4().hex, session_id=visitor, title=title)
    session.add(row)
    session.flush()
    return row


def owned(session: Session, visitor: str, conversation_id: str) -> Conversation:
    row = session.get(Conversation, conversation_id)
    if row is None or row.session_id != visitor:
        raise HTTPException(404, "Conversation not found.")
    return row


def reserve(session: Session, visitor: str, conversation_id: str, run_id: str, seconds: float) -> Conversation:
    now = utc_now()
    result = session.execute(update(Conversation).where(
        Conversation.id == conversation_id, Conversation.session_id == visitor,
        or_(Conversation.active_run_id.is_(None), Conversation.active_until < now),
    ).values(active_run_id=run_id, active_until=now + timedelta(seconds=seconds + 30), updated_at=now))
    conversation = owned(session, visitor, conversation_id)
    if not result.rowcount:
        raise HTTPException(409, "A response is already running for this conversation.")
    return conversation
