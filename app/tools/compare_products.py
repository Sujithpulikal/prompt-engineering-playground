from sqlalchemy.orm import Session

from app.database.repository import card, product
from app.schemas.product import Comparison, Tradeoffs
from app.schemas.tools import Compare


def compare_products(session: Session, args: Compare) -> dict:
    products = [card(product(session, item_id)) for item_id in args.product_ids]
    price_range = {item.price for item in products}
    rating_range = {item.rating for item in products}
    tradeoffs = []
    for item in products:
        advantages = []
        limitations = []
        if len(price_range) > 1 and item.price == min(price_range):
            advantages.append("Lowest price in this comparison")
        if len(rating_range) > 1 and item.rating == max(rating_range):
            advantages.append("Highest rating in this comparison")
        if len(price_range) > 1 and item.price == max(price_range):
            limitations.append("Highest price in this comparison")
        if not item.stock_quantity:
            limitations.append("Out of stock")
        tradeoffs.append(Tradeoffs(product_id=item.id, advantages=advantages, limitations=limitations))
    return Comparison(products=products, tradeoffs=tradeoffs).model_dump()
