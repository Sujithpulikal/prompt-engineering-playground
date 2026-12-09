from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.agent import FinalAnswer, RunMetrics
from app.schemas.tools import ProductID

ConversationID = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: ConversationID | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class ChatResponse(BaseModel):
    conversation_id: str
    answer: FinalAnswer
    run: RunMetrics


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    role: str
    content: str
    details: FinalAnswer | None = None


class ConversationHistory(ConversationSummary):
    messages: list[MessageView]


class WishlistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    product_id: ProductID


class Health(BaseModel):
    status: str
    database: bool | None = None
    gemini_configured: bool | None = None
    model: str | None = None
