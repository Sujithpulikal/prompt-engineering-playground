from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database.models import Product
from app.schemas.product import ProductCard
from app.schemas.tools import Search, Specs


class CatalogError(ValueError):
    pass


def product(session: Session, product_id: int) -> Product:
    item = session.get(Product, product_id)
    if item is None:
        raise CatalogError(f"Product {product_id} was not found in the demonstration catalog.")
    return item


def card(item: Product) -> ProductCard:
    return ProductCard.model_validate(item)


def matches_specs(actual: Specs, required: Specs) -> bool:
    for key, value in required.items():
        candidate = actual.get(key)
        if isinstance(candidate, str) and isinstance(value, str):
            if candidate.casefold() != value.casefold():
                return False
        elif isinstance(candidate, bool) != isinstance(value, bool) or candidate != value:
            return False
    return True


def search(session: Session, args: Search) -> list[Product]:
    query = select(Product)
    for column, value in [(Product.category, args.category), (Product.brand, args.brand)]:
        if value:
            query = query.where(func.lower(column) == value.strip().lower())
    if args.keyword:
        keyword = args.keyword.strip().lower()
        query = query.where(or_(*(func.lower(column).contains(keyword, autoescape=True) for column in
                                  (Product.name, Product.brand, Product.description, Product.category))))
    if args.min_price is not None:
        query = query.where(Product.price >= args.min_price)
    if args.max_price is not None:
        query = query.where(Product.price <= args.max_price)
    if args.minimum_rating is not None:
        query = query.where(Product.rating >= args.minimum_rating)
    if args.in_stock_only:
        query = query.where(Product.stock_quantity > 0)
    order = {"price_asc": Product.price, "price_desc": Product.price.desc(), "rating": Product.rating.desc()}
    rows = session.scalars(query.order_by(order[args.sort_by], Product.id))
    return [item for item in rows if matches_specs(item.specifications, args.specifications)]
