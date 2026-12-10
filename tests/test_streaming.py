import asyncio
import json

import httpx

from conftest import ScriptedGemini, call, final, response


def test_sse_emits_real_actions_and_persisted_metrics(factory):
    gateway = ScriptedGemini(response(call("search_products", {"category": "Laptops"})), final())
    app = factory(gateway)

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            result = await client.post("/api/chat/stream", json={"message": "Laptops"})
            assert result.headers["content-type"].startswith("text/event-stream")
            data = [json.loads(line[6:]) for line in result.text.splitlines() if line.startswith("data: ")]
            assert [event["event_type"] for event in data] == [
                "run_started", "model_requested", "model_completed", "tool_selected", "tool_started",
                "tool_completed", "model_requested", "model_completed", "final_response", "run_completed",
            ]
            assert data[5]["data"]["product_count"] == 7
            assert all(event["timestamp"] and event["run_id"] == data[0]["run_id"] for event in data)
            persisted = await client.get("/api/agent/runs/" + data[0]["run_id"])
            assert persisted.json()["total_tool_calls"] == 1
    asyncio.run(exercise())


def test_sse_quick_replies_preserve_history_for_shopping_followups(factory):
    gateway = ScriptedGemini(final("Here are some laptops."), final("I'll compare those options."))
    app = factory(gateway)

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            first = await client.post("/api/chat", json={"message": "Find laptops under ₹60,000"})
            conversation_id = first.json()["conversation_id"]
            quick_messages = {
                "HI! 👋": "Hi!",
                "Who are you?": "I can help you find and compare products",
                "What is the capital of France?": "I can help you find and compare products",
                "asdfgh": "What are you shopping for?",
                "Thanks!": "You're welcome!",
            }
            for message, expected in quick_messages.items():
                result = await client.post("/api/chat/stream", json={
                    "message": message, "conversation_id": conversation_id,
                })
                assert result.status_code == 200
                events = [json.loads(line[6:]) for line in result.text.splitlines() if line.startswith("data: ")]
                assert [event["event_type"] for event in events] == ["run_started", "final_response", "run_completed"]
                assert events[1]["data"]["text"].startswith(expected)
                metrics = events[2]["data"]
                assert metrics["status"] == "completed"
                assert metrics["total_iterations"] == metrics["total_tool_calls"] == 0
            assert len(gateway.history) == 1

            followup = await client.post("/api/chat", json={
                "message": "Which of those would you choose?", "conversation_id": conversation_id,
            })
            assert followup.json()["answer"]["text"] == "I'll compare those options."
            assert gateway.history[1][0].parts[0].text == "Find laptops under ₹60,000"
            assert gateway.history[1][-2].parts[0].text == "You're welcome!"

    asyncio.run(exercise())


def test_stream_disconnect_cancels_run_and_releases_conversation(factory):
    from sqlalchemy import select

    from app.database.models import AgentRun, Conversation

    class WaitingGateway:
        async def generate(self, messages):
            await asyncio.Event().wait()

    app = factory(WaitingGateway())

    async def exercise():
        disconnect = asyncio.Event()
        first = True
        body = b'{"message":"Start a slow run"}'

        async def receive():
            nonlocal first
            if first:
                first = False
                return {"type": "http.request", "body": body, "more_body": False}
            await disconnect.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if b"event: model_requested" in message.get("body", b""):
                disconnect.set()

        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "POST", "scheme": "http",
            "path": "/api/chat/stream", "raw_path": b"/api/chat/stream",
            "root_path": "", "query_string": b"", "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 10000), "server": ("localhost", 8000),
        }
        async with asyncio.timeout(5):
            await app(scope, receive, send)
            while True:
                with app.state.sessions() as session:
                    run = session.scalar(select(AgentRun))
                    if run and run.status == "cancelled":
                        assert session.get(Conversation, run.conversation_id).active_run_id is None
                        return
                await asyncio.sleep(.01)
    asyncio.run(exercise())
