from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.database.models import AgentRun, Conversation
from app.dependencies import DB, Visitor
from app.schemas.agent import RunMetrics
from app.schemas.chat import ConversationID

router = APIRouter(tags=["agent"])


@router.get("/api/agent/runs/{run_id}", response_model=RunMetrics)
def run_details(run_id: ConversationID, session: DB, visitor: Visitor):
    run = session.scalar(select(AgentRun).join(Conversation, Conversation.id == AgentRun.conversation_id)
                         .where(AgentRun.id == run_id, Conversation.session_id == visitor))
    if run is None:
        raise HTTPException(404, "Agent run not found.")
    return run
