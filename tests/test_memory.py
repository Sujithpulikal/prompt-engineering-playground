import asyncio

import httpx

from conftest import ScriptedGemini, final


def test_recent_history_and_conversation_isolation(factory):
    gateway = ScriptedGemini(final("I can help with laptops."), final("I'll keep that budget."))
    app = factory(gateway)

    async def exchange():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            started = (await client.post("/api/chat", json={"message": "Laptops under ₹60,000"})).json()
            cid = started["conversation_id"]
            await client.post("/api/chat", json={"conversation_id": cid, "message": "Only 16 GB RAM"})
            restored = (await client.get(f"/api/conversations/{cid}")).json()
            assert len(restored["messages"]) == 4
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as stranger:
                assert (await stranger.get(f"/api/conversations/{cid}")).status_code == 404
                assert (await stranger.get(f"/api/agent/runs/{started['run']['id']}")).status_code == 404
                assert (await stranger.get("/api/conversations")).json() == []
            assert (await client.delete(f"/api/conversations/{cid}")).status_code == 204
            assert (await client.get(f"/api/conversations/{cid}")).status_code == 404
    asyncio.run(exchange())
    assert "60,000" in gateway.history[1][0].parts[0].text
    assert gateway.history[1][1].role == "model"


def test_same_conversation_has_one_active_run(factory):
    async def exercise():
        entered = asyncio.Event()
        proceed = asyncio.Event()

        class Controlled(ScriptedGemini):
            async def generate(self, messages):
                entered.set()
                await proceed.wait()
                return await super().generate(messages)

        app = factory(Controlled(final()))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            cid = (await client.post("/api/conversations")).json()["id"]
            first = asyncio.create_task(client.post("/api/chat", json={"conversation_id": cid, "message": "First"}))
            async with asyncio.timeout(5):
                await entered.wait()
                try:
                    assert (await client.post("/api/chat", json={"conversation_id": cid, "message": "Second"})).status_code == 409
                    assert (await client.delete(f"/api/conversations/{cid}")).status_code == 409
                finally:
                    proceed.set()
                assert (await first).status_code == 200
    asyncio.run(exercise())
