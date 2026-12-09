import pytest
from pydantic import ValidationError

from app.agent.dispatcher import dispatch
from app.agent.guardrails import Evidence, verify_answer
from app.schemas.agent import ModelAnswer
from app.schemas.chat import ChatRequest


@pytest.mark.parametrize("value", ["   ", "", "a" * 4001])
def test_input_limit(value):
    with pytest.raises(ValidationError):
        ChatRequest(message=value)


def test_recommendations_use_evidence_and_db(sessions):
    with sessions() as session:
        evidence = Evidence()
        args = {"category": "Laptops", "max_price": 60000, "specifications": {"ram_gb": 16}}
        evidence.observe("search_products", args, dispatch(session, "search_products", args).result)
        for item in (1, 6):
            arguments = {"product_id": item}
            evidence.observe("get_product_details", arguments, dispatch(session, "get_product_details", arguments).result)
        answer = ModelAnswer.model_validate({
            "text": "Demonstration picks",
            "constraints": {"category": "Laptops", "maximum_budget": 60000, "specifications": {"ram_gb": 16}},
            "recommendations": [
                {"product_id": 999, "explanation": "Fabricated"},
                {"product_id": 1, "explanation": "Wrong RAM"},
                {"product_id": 6, "explanation": "Higher ceiling", "optional_alternative": True},
                {"product_id": 3, "explanation": "Matches"},
            ],
        })
        result = verify_answer(session, answer, evidence)
    assert [item.product.id for item in result.recommendations] == [6, 3]
    assert result.recommendations[0].budget_compatible is False
    assert result.recommendations[1].matches_requirements and result.recommendations[1].product.price == 52990
