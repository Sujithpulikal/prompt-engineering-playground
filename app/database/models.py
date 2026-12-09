from datetime import datetime, timezone

from sqlalchemy import ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Created:
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class Updated(Created):
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)


class Product(Updated, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    brand: Mapped[str] = mapped_column(index=True)
    category: Mapped[str] = mapped_column(index=True)
    description: Mapped[str]
    price: Mapped[int] = mapped_column(index=True)
    original_price: Mapped[int | None]
    rating: Mapped[float]
    review_count: Mapped[int]
    stock_quantity: Mapped[int]
    specifications: Mapped[dict] = mapped_column(JSON)
    warranty_months: Mapped[int]
    image_url: Mapped[str]


class Conversation(Updated, Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str] = mapped_column(index=True)
    title: Mapped[str]
    active_run_id: Mapped[str | None]
    active_until: Mapped[datetime | None]


class Message(Created, Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str]
    content: Mapped[str]
    details: Mapped[dict | None] = mapped_column(JSON)


class AgentRun(Created, Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    status: Mapped[str]
    model_name: Mapped[str]
    total_iterations: Mapped[int] = mapped_column(default=0)
    total_tool_calls: Mapped[int] = mapped_column(default=0)
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    execution_time_ms: Mapped[int] = mapped_column(default=0)


class ToolExecution(Created, Base):
    __tablename__ = "tool_executions"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    tool_name: Mapped[str]
    arguments: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str]
    execution_time_ms: Mapped[int]


class Wishlist(Created, Base):
    __tablename__ = "wishlist"
    __table_args__ = (UniqueConstraint("session_id", "product_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str] = mapped_column(index=True)
