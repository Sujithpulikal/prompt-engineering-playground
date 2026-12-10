import asyncio

import httpx


def test_dashboard_catalog_health_and_wishlist(factory):
    app = factory()

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            home = await client.get("/")
            assert home.status_code == 200 and 'id="chat-form"' in home.text
            assert (await client.get("/static/js/chat.js")).status_code == 200
            assert (await client.get("/static/images/product-placeholder.png")).status_code == 200
            assert (await client.get("/health")).json() == {"status": "ok"}
            assert (await client.get("/ready")).status_code == 503
            assert (await client.get("/openapi.json")).status_code == 200
            assert len((await client.get("/api/categories")).json()) == 7
            page = (await client.get("/api/products?category=Laptops&ram_gb=16&page_size=2")).json()
            assert len(page["items"]) == 2 and page["total"] == 5
            assert (await client.get("/api/products/1")).json()["demonstration"]
            assert (await client.get("/api/products/999")).status_code == 404
            assert (await client.get("/api/products?min_price=10&max_price=5")).status_code == 422
            compare = await client.post("/api/products/compare", json={"product_ids": [1, 2]})
            assert len(compare.json()["products"]) == 2
            for _ in range(2):
                assert (await client.post("/api/wishlist", json={"product_id": 1})).status_code == 201
            assert len((await client.get("/api/wishlist")).json()) == 1
            assert (await client.delete("/api/wishlist/1")).status_code == 204
            assert (await client.get("/api/wishlist")).json() == []
            assert (await client.post("/api/chat", json={"message": "   "})).status_code == 422
            greeting = (await client.post("/api/chat", json={"message": "Hello"})).json()
            assert greeting["answer"]["text"].startswith("Hi!")
            assert greeting["run"]["status"] == "completed"
            assert greeting["run"]["total_iterations"] == greeting["run"]["total_tool_calls"] == 0
            missing = (await client.post("/api/chat", json={"message": "Find a laptop"})).json()
            assert missing["run"]["status"] == "failed" and "GEMINI_API_KEY" in missing["answer"]["text"]
    asyncio.run(exercise())
