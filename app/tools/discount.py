from sqlalchemy.orm import Session

from app.database.repository import card, product
from app.schemas.tools import ProductArgument


def calculate_discount(session: Session, args: ProductArgument) -> dict:
    item = product(session, args.product_id)
    original = item.original_price
    amount = original - item.price if original and original > item.price else 0
    return {"discount_amount": amount, "discount_percentage": round(100 * amount / original, 2) if amount else 0,
            "products": [card(item).model_dump()]}
