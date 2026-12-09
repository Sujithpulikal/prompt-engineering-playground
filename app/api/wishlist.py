from fastapi import APIRouter, Response
from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert

from app.database.models import Product, Wishlist
from app.database.repository import card, product
from app.dependencies import DB, Visitor
from app.schemas.chat import WishlistRequest
from app.schemas.product import ProductCard
from app.schemas.tools import ProductID

router = APIRouter(prefix="/api/wishlist", tags=["wishlist"])


@router.get("", response_model=list[ProductCard])
def wishlist(session: DB, visitor: Visitor):
    query = select(Product).join(Wishlist, Wishlist.product_id == Product.id).where(Wishlist.session_id == visitor)
    return [card(item) for item in session.scalars(query.order_by(Wishlist.id.desc()))]


@router.post("", response_model=ProductCard, status_code=201)
def add(body: WishlistRequest, session: DB, visitor: Visitor):
    item = product(session, body.product_id)
    session.execute(insert(Wishlist).values(product_id=item.id, session_id=visitor).on_conflict_do_nothing())
    session.commit()
    return card(item)


@router.delete("/{product_id}", status_code=204)
def remove(product_id: ProductID, session: DB, visitor: Visitor):
    session.execute(delete(Wishlist).where(Wishlist.session_id == visitor, Wishlist.product_id == product_id))
    session.commit()
    return Response(status_code=204)
