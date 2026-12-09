from sqlalchemy.orm import Session

from app.database.repository import card, product
from app.schemas.tools import ProductArgument


def check_availability(session: Session, args: ProductArgument) -> dict:
    item = product(session, args.product_id)
    return {"in_stock": item.stock_quantity > 0, "stock_quantity": item.stock_quantity,
            "products": [card(item).model_dump()]}
