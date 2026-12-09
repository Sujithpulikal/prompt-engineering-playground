from sqlalchemy import func, select

from app.agent.dispatcher import dispatch
from app.database.models import Product
from app.database.seed import seed


def test_idempotent_seed_and_search(sessions):
    seed(sessions)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Product)) == 63
        result = dispatch(session, "search_products", {
            "category": "laptops", "max_price": 60000, "specifications": {"ram_gb": 16},
        }).result
        assert len(result["products"]) == 3
        assert all(item["specifications"]["ram_gb"] == 16 and item["price"] <= 60000 for item in result["products"])
        assert dispatch(session, "search_products", {"keyword": "%"}).result["total"] == 0
        assert dispatch(session, "search_products", {"category": "Laptops", "max_price": 10000,
                                                       "specifications": {"ram_gb": 32}}).result["total"] == 0


def test_calculations_comparison_stock_and_alternatives(sessions):
    with sessions() as session:
        comparison = dispatch(session, "compare_products", {"product_ids": [1, 2]}).result
        first, second = comparison["products"]
        assert [first["id"], second["id"]] == [1, 2]
        assert "Out of stock" in comparison["tradeoffs"][1]["limitations"]
        together = dispatch(session, "check_budget", {"product_ids": [1, 2], "maximum_budget": 50000,
                                                        "purchase_together": True}).result
        assert together["total_price"] == first["price"] + second["price"]
        assert together["combined"]["amount_exceeding_budget"] == together["total_price"] - 50000
        assert all(item["affordable"] for item in together["individual"])
        alternatives = dispatch(session, "check_budget", {"product_ids": [1, 2], "maximum_budget": 50000}).result
        assert alternatives["combined"] is None and alternatives["purchase_mode"] == "alternatives"
        assert not dispatch(session, "check_availability", {"product_id": 2}).result["in_stock"]
        assert dispatch(session, "calculate_discount", {"product_id": 1}).result["discount_amount"] == 0
        assert dispatch(session, "calculate_discount", {"product_id": 2}).result["discount_amount"] == 1000
        peers = dispatch(session, "find_alternatives", {"product_id": 2, "maximum_budget": 60000}).result["products"]
        assert peers and all(item["id"] != 2 and item["stock_quantity"] > 0 and item["price"] <= 60000 for item in peers)
