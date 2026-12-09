from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ProductID = Annotated[int, Field(gt=0, le=2**63 - 1)]
Money = Annotated[int, Field(ge=0, le=1_000_000_000)]
Specs = dict[str, str | bool | int | float]
ShortText = Annotated[str, Field(min_length=1, max_length=100)]
Sort = Literal["price_asc", "price_desc", "rating"]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Search(Arguments):
    category: ShortText | None = None
    keyword: ShortText | None = None
    brand: ShortText | None = None
    min_price: Money | None = None
    max_price: Money | None = None
    minimum_rating: float | None = Field(None, ge=0, le=5)
    in_stock_only: bool = True
    specifications: Specs = Field(default_factory=dict, max_length=15, description="Exact values keyed by catalog fields, e.g. ram_gb: 16.")
    limit: int = Field(10, ge=1, le=30)
    sort_by: Sort = "price_asc"

    @model_validator(mode="after")
    def valid_range(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("Minimum price exceeds maximum price.")
        return self


class ProductArgument(Arguments):
    product_id: ProductID


class ProductList(Arguments):
    product_ids: list[ProductID] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def unique_ids(self):
        if len(set(self.product_ids)) != len(self.product_ids):
            raise ValueError("Use distinct product IDs.")
        return self


class Compare(ProductList):
    product_ids: list[ProductID] = Field(min_length=2, max_length=5)


class Budget(ProductList):
    maximum_budget: Money
    purchase_together: bool = False


class Alternatives(ProductArgument):
    maximum_budget: Money | None = None
    limit: int = Field(5, ge=1, le=15)
