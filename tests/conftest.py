import json

import pytest
from google.genai import types
from pydantic import SecretStr

from app.agent.gemini_client import read_turn
from app.config import Settings
from app.database.seed import seed
from app.main import create_app


class ScriptedGemini:
    def __init__(self, *turns):
        self.turns = list(turns)
        self.history = []

    async def generate(self, messages):
        self.history.append(list(messages))
        next_turn = self.turns.pop(0)
        if isinstance(next_turn, Exception):
            raise next_turn
        return read_turn(next_turn)


def response(*parts, usage=False):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(prompt_token_count=100, candidates_token_count=20)
        if usage else None)


def final(text="How can I help?", **fields):
    return response(types.Part(text=json.dumps({"text": text, **fields})), usage=True)


def call(name, args, identifier="test-call", signature=None):
    return types.Part(function_call=types.FunctionCall(name=name, args=args, id=identifier),
                      thought_signature=signature)


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, gemini_api_key=SecretStr(""), database_url=f"sqlite:///{tmp_path / 'test.db'}")


@pytest.fixture
def factory(settings):
    def build(gateway=None, **overrides):
        app = create_app(settings.model_copy(update=overrides), gateway)
        seed(app.state.sessions)
        return app
    return build


@pytest.fixture
def sessions(factory):
    return factory().state.sessions
