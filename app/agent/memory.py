from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Message


def recent_messages(session: Session, conversation_id: str, limit: int) -> list[tuple[str, str]]:
    query = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id.desc()).limit(limit)
    rows = list(reversed(session.scalars(query).all()))
    if rows and rows[0].role == "assistant":
        rows.pop(0)
    history = []
    for row in rows:
        content = row.content
        if row.details:
            ids = [str(item["product"]["id"]) for item in row.details["recommendations"]]
            comparison = row.details.get("comparison")
            if comparison:
                ids.extend(str(item["id"]) for item in comparison["products"])
            if ids:
                content += "\nCatalog product IDs from this response: " + ", ".join(dict.fromkeys(ids))
        history.append(("user" if row.role == "user" else "model", content))
    return history
