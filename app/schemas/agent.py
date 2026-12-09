from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.product import Comparison, ProductCard
from app.schemas.tools import Arguments, Money, ProductID, ShortText, Specs


class Constraints(Arguments):
    category: ShortText | None = None
    maximum_budget: Money | None = None
    specifications: Specs = Field(default_factory=dict, max_length=15)
    in_stock_only: bool = True


class RecommendationCandidate(Arguments):
    product_id: ProductID
    explanation: str = Field(max_length=600)
    optional_alternative: bool = False


class ModelAnswer(Arguments):
    text: str = Field(min_length=1, max_length=6000)
    recommendations: list[RecommendationCandidate] = Field(default_factory=list, max_length=10)
    constraints: Constraints | None = None


class Recommendation(BaseModel):
    product: ProductCard
    explanation: str
    optional_alternative: bool
    budget_compatible: bool | None
    matches_requirements: bool


class FinalAnswer(BaseModel):
    text: str
    recommendations: list[Recommendation] = Field(default_factory=list)
    comparison: Comparison | None = None


class RunMetrics(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    conversation_id: str
    status: str
    model_name: str
    total_iterations: int = 0
    total_tool_calls: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    execution_time_ms: int = 0
    created_at: datetime | None = None
