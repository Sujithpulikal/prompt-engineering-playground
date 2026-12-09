from sqlalchemy.orm import Session

from app.database.repository import card, product
from app.schemas.tools import ProductArgument


def get_product_details(session: Session, args: ProductArgument) -> dict:
    return {"products": [card(product(session, args.product_id)).model_dump()]}
