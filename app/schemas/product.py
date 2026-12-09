from pydantic import BaseModel, ConfigDict

from app.schemas.tools import Specs


class ProductCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    brand: str
    category: str
    description: str
    price: int
    original_price: int | None
    rating: float
    review_count: int
    stock_quantity: int
    specifications: Specs
    warranty_months: int
    image_url: str
    demonstration: bool = True


class ProductPage(BaseModel):
    items: list[ProductCard]
    total: int
    page: int
    page_size: int


class Tradeoffs(BaseModel):
    product_id: int
    advantages: list[str]
    limitations: list[str]


class Comparison(BaseModel):
    products: list[ProductCard]
    tradeoffs: list[Tradeoffs]
