from dataclasses import replace

import pytest

from app.agent.dispatcher import dispatch
from app.agent.tool_registry import TOOLS


@pytest.mark.parametrize(("name", "args"), [
    ("shell", {}), ("get_product_details", {"product_id": 0}), ("get_product_details", {"product_id": "1"}),
    ("get_product_details", {"product_id": 999}), ("check_budget", {"product_ids": [1], "maximum_budget": -1}),
    ("search_products", {"limit": 31}), ("compare_products", {"product_ids": [1, 1]}),
])
def test_bad_tool_calls(sessions, name, args):
    with sessions() as session:
        result = dispatch(session, name, args)
    assert result.status == "failed" and result.result["error"]


def test_tool_failure_is_sanitized(sessions, monkeypatch):
    def fail(*_):
        raise RuntimeError("sensitive internals")
    monkeypatch.setitem(TOOLS, "search_products", replace(TOOLS["search_products"], function=fail))
    with sessions() as session:
        result = dispatch(session, "search_products", {})
    assert result.status == "failed" and "sensitive internals" not in str(result.result)
