from sqlalchemy.orm import Session

from app.database.repository import card, search
from app.schemas.tools import Search


def search_products(session: Session, args: Search) -> dict:
    items = search(session, args)
    return {"products": [card(item).model_dump() for item in items[:args.limit]], "total": len(items)}
