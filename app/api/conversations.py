from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import delete, or_, select

from app.database.models import Conversation, Message, utc_now
from app.dependencies import DB, Visitor
from app.schemas.chat import ConversationHistory, ConversationID, ConversationSummary, MessageView
from app.services.conversation_service import create, owned

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.post("", response_model=ConversationSummary, status_code=201)
def new_conversation(session: DB, visitor: Visitor):
    row = create(session, visitor)
    session.commit()
    return row


@router.get("", response_model=list[ConversationSummary])
def list_conversations(session: DB, visitor: Visitor):
    return session.scalars(select(Conversation).where(Conversation.session_id == visitor)
                           .order_by(Conversation.updated_at.desc())).all()


@router.get("/{conversation_id}", response_model=ConversationHistory)
def history(conversation_id: ConversationID, session: DB, visitor: Visitor):
    row = owned(session, visitor, conversation_id)
    messages = session.scalars(select(Message).where(Message.conversation_id == row.id).order_by(Message.id))
    return ConversationHistory(**ConversationSummary.model_validate(row).model_dump(),
                               messages=[MessageView.model_validate(message) for message in messages])


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: ConversationID, session: DB, visitor: Visitor):
    result = session.execute(delete(Conversation).where(
        Conversation.id == conversation_id, Conversation.session_id == visitor,
        or_(Conversation.active_run_id.is_(None), Conversation.active_until < utc_now())))
    if not result.rowcount:
        owned(session, visitor, conversation_id)
        raise HTTPException(409, "Wait for the current run before deleting this conversation.")
    session.commit()
    return Response(status_code=204)
