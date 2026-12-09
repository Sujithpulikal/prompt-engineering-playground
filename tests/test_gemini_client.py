import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from google.genai import errors, types

from app.agent.gemini_client import AgentError, GeminiClient, read_turn


@pytest.mark.parametrize("status", [429, 503])
def test_transient_retry_is_bounded(settings, status):
    header = httpx.Response(status, headers={"Retry-After": "0"})
    failure = errors.APIError(status, {"error": {"message": "private upstream data"}}, header)
    generate = AsyncMock(side_effect=failure)
    api = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    client = GeminiClient(settings)
    with pytest.raises(AgentError, match="rate limited|temporarily unavailable") as caught:
        asyncio.run(client.request(api, [], types.GenerateContentConfig()))
    assert generate.await_count == settings.max_retries + 1
    assert "private" not in str(caught.value)


@pytest.mark.parametrize(("status", "message"), [(403, "API key"), (404, "model is unavailable")])
def test_permanent_errors_do_not_retry(settings, status, message):
    generate = AsyncMock(side_effect=errors.APIError(status, {"error": {"message": "sensitive"}}))
    api = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    with pytest.raises(AgentError, match=message):
        asyncio.run(GeminiClient(settings).request(api, [], types.GenerateContentConfig()))
    assert generate.await_count == 1


def test_empty_provider_response():
    with pytest.raises(AgentError, match="no usable answer"):
        read_turn(types.GenerateContentResponse())


def test_sdk_serializes_native_tool_feedback(settings, monkeypatch):
    import base64
    import json

    from google import genai
    from pydantic import SecretStr

    from app.agent.gemini_client import function_results, prepare_messages

    requests = []
    signature = base64.b64encode(b"retained").decode()

    def provider(request):
        body = json.loads(request.content)
        requests.append(body)
        if len(requests) == 1:
            return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [
                {"functionCall": {"name": "get_product_details", "id": "call-1", "args": {"product_id": 3}},
                 "thoughtSignature": signature},
            ]}}]})
        return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [
            {"text": '{"text":"Catalog answer"}'},
        ]}}]})

    original_client = genai.Client

    def client_with_transport(**kwargs):
        kwargs["http_options"].async_client_args = {"transport": httpx.MockTransport(provider)}
        return original_client(**kwargs)

    monkeypatch.setattr(genai, "Client", client_with_transport)
    gateway = GeminiClient(settings.model_copy(update={"gemini_api_key": SecretStr("mock-transport-key")}))

    async def exercise():
        messages = prepare_messages([("user", "Get product 3")])
        first = await gateway.generate(messages)
        messages.extend([first.content, function_results([(first.calls[0], {"products": [{"id": 3}]})])])
        answer = await gateway.generate(messages)
        assert answer.text == '{"text":"Catalog answer"}'

    asyncio.run(exercise())
    assert len(requests[0]["tools"][0]["functionDeclarations"]) == 7
    model_part = requests[1]["contents"][-2]["parts"][0]
    assert model_part["thoughtSignature"] == signature
    assert model_part["functionCall"]["id"] == "call-1"
    tool_part = requests[1]["contents"][-1]["parts"][0]["functionResponse"]
    assert tool_part == {"id": "call-1", "name": "get_product_details", "response": {"products": [{"id": 3}]}}
