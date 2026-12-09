"""Translate between the manual loop and the official Gemini SDK."""

import asyncio
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

import httpx
from google import genai
from google.genai import errors, types

from app.agent.tool_registry import TOOLS
from app.config import Settings
from app.utils.retry import retry_delay

SYSTEM_PROMPT = (Path(__file__).parents[1] / "prompts" / "system_prompt.md").read_text()


class AgentError(Exception):
    pass


@dataclass
class ModelTurn:
    content: types.Content
    calls: list[types.FunctionCall]
    text: str
    input_tokens: int | None
    output_tokens: int | None


def prepare_messages(history: list[tuple[str, str]]) -> list[types.Content]:
    return [types.Content(role=role, parts=[types.Part(text=text)]) for role, text in history]


def function_results(results: list[tuple[types.FunctionCall, dict]]) -> types.Content:
    return types.Content(role="user", parts=[
        types.Part(function_response=types.FunctionResponse(name=call.name, id=call.id, response=result))
        for call, result in results
    ])


def read_turn(response: types.GenerateContentResponse) -> ModelTurn:
    candidate = response.candidates[0] if response.candidates else None
    content = candidate.content if candidate else None
    if not content or not content.parts:
        raise AgentError("Gemini returned no usable answer. Try rephrasing your request.")
    calls = [part.function_call for part in content.parts if part.function_call]
    text = "".join(part.text for part in content.parts if part.text and not part.thought)
    if not calls and not text.strip():
        raise AgentError("Gemini returned no usable answer. Try rephrasing your request.")
    usage = response.usage_metadata
    return ModelTurn(content, calls, text, usage.prompt_token_count if usage else None,
                     usage.candidates_token_count if usage else None)


class GeminiClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def generate(self, messages: list[types.Content]) -> ModelTurn:
        if not self.settings.api_key:
            raise AgentError("Set GEMINI_API_KEY in .env and restart to enable the shopping assistant.")
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            tools=[types.Tool(function_declarations=[tool.declaration(name) for name, tool in TOOLS.items()])],
        )
        client = genai.Client(api_key=self.settings.api_key, http_options=types.HttpOptions(
            timeout=int(self.settings.request_timeout * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
        ))
        async with client.aio as api:
            return read_turn(await self.request(api, messages, config))

    async def request(self, api, messages, config) -> types.GenerateContentResponse:
        deadline = monotonic() + self.settings.request_timeout
        for attempt in range(self.settings.max_retries + 1):
            headers = None
            try:
                async with asyncio.timeout(max(0, deadline - monotonic())):
                    return await api.models.generate_content(
                        model=self.settings.gemini_model, contents=messages, config=config)
            except errors.APIError as error:
                code = error.code
                if code in {401, 403} or (code == 400 and "API_KEY_INVALID" in str(error)):
                    raise AgentError("Gemini rejected the API key. Check GEMINI_API_KEY in .env.") from None
                if code == 404:
                    raise AgentError("The configured Gemini model is unavailable. Check GEMINI_MODEL in .env.") from None
                if code not in {408, 429, 500, 502, 503, 504}:
                    raise AgentError("Gemini rejected the request. Check the model configuration or try a shorter message.") from None
                message = ("Gemini is rate limited. Try again later." if code == 429
                           else "Gemini is temporarily unavailable. Try again later.")
                response = getattr(error, "response", None)
                headers = response.headers if response is not None else None
            except (TimeoutError, httpx.TimeoutException):
                message = "The Gemini request timed out. Try again."
            except httpx.TransportError:
                message = "Could not connect to Gemini. Try again."
            delay = retry_delay(headers, attempt)
            if attempt == self.settings.max_retries or monotonic() + delay >= deadline:
                raise AgentError(message) from None
            await asyncio.sleep(delay)
        raise AssertionError("Retry limit exhausted")
