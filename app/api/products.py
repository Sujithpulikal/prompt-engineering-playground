from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.database.models import Product
from app.database.repository import card, product
from app.dependencies import DB
from app.schemas.product import Comparison, ProductCard, ProductPage
from app.schemas.tools import Compare, Money, ProductID, Search, ShortText, Sort
from app.services.product_service import page_of_products
from app.tools.compare_products import compare_products

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/products", response_model=ProductPage)
def products(session: DB, page: Annotated[int, Query(ge=1)] = 1,
             page_size: Annotated[int, Query(ge=1, le=30)] = 12,
             category: ShortText | None = None, keyword: ShortText | None = None,
             brand: ShortText | None = None, min_price: Money | None = None,
             max_price: Money | None = None, minimum_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
             ram_gb: Annotated[int | None, Query(ge=1, le=128)] = None,
             in_stock_only: bool = False, sort_by: Sort = "price_asc"):
    filters = Search(category=category, keyword=keyword, brand=brand, min_price=min_price,
                     max_price=max_price, minimum_rating=minimum_rating,
                     specifications={"ram_gb": ram_gb} if ram_gb is not None else {},
                     in_stock_only=in_stock_only, sort_by=sort_by)
    return page_of_products(session, filters, page, page_size)


@router.post("/products/compare", response_model=Comparison)
def compare(body: Compare, session: DB):
    return compare_products(session, body)


@router.get("/products/{product_id}", response_model=ProductCard)
def details(product_id: ProductID, session: DB):
    return card(product(session, product_id))


@router.get("/categories", response_model=list[str])
def categories(session: DB):
    return list(session.scalars(select(Product.category).distinct().order_by(Product.category)))
