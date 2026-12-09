from dataclasses import dataclass
from typing import Callable

from sqlalchemy.orm import Session

from app.schemas.tools import Alternatives, Arguments, Budget, Compare, ProductArgument, Search
from app.tools.alternatives import find_alternatives
from app.tools.availability import check_availability
from app.tools.check_budget import check_budget
from app.tools.compare_products import compare_products
from app.tools.discount import calculate_discount
from app.tools.product_details import get_product_details
from app.tools.search_products import search_products


@dataclass(frozen=True)
class Tool:
    description: str
    schema: type[Arguments]
    function: Callable[[Session, Arguments], dict]

    def declaration(self, name: str) -> dict:
        return {"name": name, "description": self.description,
                "parameters_json_schema": self.schema.model_json_schema()}


TOOLS = {
    "search_products": Tool("Filter the demonstration catalog. Prices are whole INR. Use exact catalog specification keys.", Search, search_products),
    "get_product_details": Tool("Read specifications and catalog data for a known product ID.", ProductArgument, get_product_details),
    "compare_products": Tool("Compare two to five distinct catalog products.", Compare, compare_products),
    "check_budget": Tool("Check each product in whole INR. Set purchase_together for combined spending.", Budget, check_budget),
    "check_availability": Tool("Check stock for a catalog product.", ProductArgument, check_availability),
    "find_alternatives": Tool("Find in-stock similar products in the same category, optionally under a budget.", Alternatives, find_alternatives),
    "calculate_discount": Tool("Calculate a product's discount from its stored original and current prices.", ProductArgument, calculate_discount),
}
