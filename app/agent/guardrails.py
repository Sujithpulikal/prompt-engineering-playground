from dataclasses import dataclass, field

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agent.gemini_client import AgentError
from app.database.repository import card, matches_specs
from app.database.models import Product
from app.schemas.agent import Constraints, FinalAnswer, ModelAnswer, Recommendation
from app.schemas.product import Comparison
from app.schemas.tools import Search


def parse_answer(text: str) -> ModelAnswer:
    clean = text.strip()
    if clean.startswith("```json") and clean.endswith("```"):
        clean = clean[7:-3].strip()
    try:
        return ModelAnswer.model_validate_json(clean)
    except ValidationError:
        raise AgentError("Gemini returned an invalid answer. Please try again.") from None


@dataclass
class Evidence:
    ids: set[int] = field(default_factory=set)
    searches: list[Search] = field(default_factory=list)
    comparison: Comparison | None = None
    budget: int | None = None
    unaffordable_bundle: bool = False

    def observe(self, name: str, arguments: dict, result: dict) -> None:
        self.ids.update(item["id"] for item in result.get("products", []))
        if name == "search_products":
            self.searches.append(Search.model_validate(arguments))
        if name == "compare_products":
            self.comparison = Comparison.model_validate(result)
        if name == "check_budget":
            self.budget = result["maximum_budget"]
            self.unaffordable_bundle = bool(result["combined"] and not result["combined"]["affordable"])


def verify_answer(session: Session, answer: ModelAnswer, evidence: Evidence) -> FinalAnswer:
    constraints = answer.constraints or Constraints()
    budgets = [value for value in [constraints.maximum_budget, evidence.budget] if value is not None]
    for search in evidence.searches:
        if search.max_price is not None:
            budgets.append(search.max_price)
    maximum_budget = min(budgets, default=None)
    recommendations = []
    seen = set()
    for candidate in answer.recommendations:
        if candidate.product_id not in evidence.ids or candidate.product_id in seen:
            continue
        item = session.get(Product, candidate.product_id)
        if item is None:
            continue
        seen.add(item.id)
        affordable = item.price <= maximum_budget if maximum_budget is not None else None
        matching_search = not evidence.searches or any(
            (not search.category or item.category.casefold() == search.category.casefold())
            and (not search.brand or item.brand.casefold() == search.brand.casefold())
            and (not search.in_stock_only or item.stock_quantity > 0)
            and (search.minimum_rating is None or item.rating >= search.minimum_rating)
            and (search.min_price is None or item.price >= search.min_price)
            and (search.max_price is None or item.price <= search.max_price)
            and matches_specs(item.specifications, search.specifications)
            for search in evidence.searches
        )
        matches = (
            answer.constraints is not None and affordable is not False and not evidence.unaffordable_bundle
            and (not constraints.category or item.category.casefold() == constraints.category.casefold())
            and (not constraints.in_stock_only or item.stock_quantity > 0)
            and matches_specs(item.specifications, constraints.specifications) and matching_search
        )
        if not matches and not candidate.optional_alternative:
            continue
        recommendations.append(Recommendation(
            product=card(item), explanation=candidate.explanation, budget_compatible=affordable,
            optional_alternative=candidate.optional_alternative, matches_requirements=matches and not candidate.optional_alternative))
    text = answer.text
    if answer.recommendations and not recommendations:
        text = "The demonstration catalog did not verify any of the proposed recommendations against the requirements."
    return FinalAnswer(text=text, recommendations=recommendations, comparison=evidence.comparison)
