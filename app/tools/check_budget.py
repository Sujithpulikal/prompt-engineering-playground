from sqlalchemy.orm import Session

from app.database.repository import card, product
from app.schemas.tools import Budget


def check_budget(session: Session, args: Budget) -> dict:
    products = [card(product(session, item_id)) for item_id in args.product_ids]

    def balance(price: int) -> dict:
        difference = args.maximum_budget - price
        return {"affordable": difference >= 0, "remaining_budget": max(0, difference),
                "amount_exceeding_budget": max(0, -difference)}

    total = sum(item.price for item in products)
    return {"maximum_budget": args.maximum_budget,
            "purchase_mode": "together" if args.purchase_together else "alternatives",
            "total_price": total if args.purchase_together else None,
            "combined": balance(total) if args.purchase_together else None,
            "individual": [{"product_id": item.id, "price": item.price, **balance(item.price)} for item in products],
            "products": [item.model_dump() for item in products]}
