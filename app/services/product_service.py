from sqlalchemy.orm import Session

from app.database.repository import card, search
from app.schemas.product import ProductPage
from app.schemas.tools import Search


def page_of_products(session: Session, filters: Search, page: int, size: int) -> ProductPage:
    items = search(session, filters)
    start = (page - 1) * size
    return ProductPage(items=[card(item) for item in items[start:start + size]],
                       total=len(items), page=page, page_size=size)
