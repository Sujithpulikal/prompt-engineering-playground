from sqlalchemy.orm import Session

from app.database.repository import card, matches_specs, product, search
from app.schemas.tools import Alternatives, Search


def find_alternatives(session: Session, args: Alternatives) -> dict:
    original = product(session, args.product_id)
    candidates = [item for item in search(session, Search(category=original.category, max_price=args.maximum_budget))
                  if item.id != original.id]

    def similarity(item):
        exact = sum(matches_specs(item.specifications, {key: value}) for key, value in original.specifications.items())
        return -exact, abs(item.price - original.price), -item.rating

    candidates.sort(key=similarity)
    return {"products": [card(item).model_dump() for item in candidates[:args.limit]], "total": len(candidates)}
