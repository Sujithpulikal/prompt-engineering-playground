# SmartBuy AI

SmartBuy AI helps shoppers turn a budget and a list of requirements into catalog recommendations. Ask a question in plain language, compare shortlisted products, and save them to a wishlist. The catalog includes 63 fictional products across seven categories. Prices, ratings, and stock are illustrative.

The project demonstrates manual agent orchestration with the official Google Gen AI SDK. FastAPI serves a Jinja2 dashboard with vanilla JavaScript. SQLAlchemy stores catalog and conversation data in SQLite. Pydantic validates configuration, APIs, and tool arguments.

## Screenshots

![SmartBuy AI dashboard](docs/dashboard.png)

![Verified recommendation cards and agent activity from a mocked run](docs/recommendations.png)

## Setup

Use Python 3.11 or newer. On systems that provide only `python3`, use it for the first command.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env`. Put your Gemini API key in `.env`. Chat will prompt for configuration until a key is available. The catalog and wishlist work without one. [Create a Gemini API key](https://aistudio.google.com/apikey)

```bash
python -m app.database.seed
uvicorn app.main:app --reload
```

Open the dashboard at <http://localhost:8000> and the interactive API reference at <http://localhost:8000/docs>. The seed command can run repeatedly and preserves existing rows.

The default model is `gemini-3.8-flash`. To see the model names available to your key, run this from the project folder after configuring `.env`:

```bash
python - <<'PY'
from google import genai
from app.config import Settings

settings = Settings()
with genai.Client(api_key=settings.api_key) as client:
    for model in client.models.list():
        if "generateContent" in (model.supported_actions or []):
            print(model.name)
PY
```

Set `GEMINI_MODEL` in `.env` and restart to use a different model. The application uses the configured model and makes no automatic model substitutions. Check pricing before choosing a model. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)

## Agent workflow

```mermaid
flowchart TD
    A[Load recent conversation and current message] --> B[Send context and tool declarations to Gemini]
    B --> C{Tool calls returned?}
    C -->|Yes| D[Validate and execute each read-only tool]
    D --> E[Append original model content and function responses]
    E --> B
    C -->|No| F[Parse answer and verify catalog evidence]
    F --> G[Save answer and finish run]
    B -. Limits or provider failure .-> G
```

`app/agent/loop.py` handles the decision and feedback cycle. `gemini_client.py` keeps native model content intact, including thought signatures, and copies call IDs into function responses. The registry and dispatcher allow only seven read-only tools.

| Tool | Purpose |
| --- | --- |
| `search_products` | Filter by category, price, rating, stock, keyword, brand, and exact specifications |
| `get_product_details` | Retrieve a catalog entry |
| `compare_products` | Compare two to five products |
| `check_budget` | Compute individual affordability or a combined budget in integer rupees |
| `check_availability` | Read catalog stock |
| `find_alternatives` | Rank available products with comparable specs |
| `calculate_discount` | Compute a discount from stored prices |

## Example questions

- Find an in-stock laptop under ₹60,000 with 16 GB RAM.
- Compare the first two laptops you just showed me.
- Which headphones have at least 30 hours of battery life?
- Find a laptop with 32 GB RAM under ₹10,000.

## API

| Method and path | Behavior |
| --- | --- |
| `POST /api/chat` | Return a completed response and run metrics. Send `message` and an optional `conversation_id`. |
| `POST /api/chat/stream` | Accept the same request and stream progress and final results over SSE. |
| `POST /api/conversations`, `GET /api/conversations` | Create and list conversations. |
| `GET /api/conversations/{id}`, `DELETE /api/conversations/{id}` | Restore history or remove a conversation. |
| `GET /api/products`, `GET /api/products/{id}` | Browse filtered, paginated catalog entries or fetch an entry. |
| `POST /api/products/compare` | Compare two to five catalog IDs directly. |
| `GET /api/categories` | List catalog categories. |
| `GET /api/wishlist`, `POST /api/wishlist`, `DELETE /api/wishlist/{product_id}` | List, add, and remove saved products. |
| `GET /api/agent/runs/{id}` | Read metrics for a run in the current session. |
| `GET /health`, `GET /ready` | Check liveness, database access, and key presence. |

## Testing and Docker

```bash
python -m pytest -v
docker compose up --build
```

Tests use temporary SQLite files and mocked Gemini responses. Docker loads `.env`, seeds at startup, and stores SQLite in the named `smartbuy-data` volume.

## Security and limitations

Keep `.env` private. Conversation and wishlist access is scoped to an anonymous browser session cookie. This local MVP has no account login, per-user quota, or live market feeds. Before exposing it publicly, add authentication and request rate limits. The Gemini API receives user messages and relevant tool results, so keep personal or confidential data out of chat.

Recommendation cards require tool evidence and use stored catalog fields for prices, specifications, ratings, and stock. The model interprets natural-language constraints and writes explanatory text. Python validates the structured requirements it receives against the database. The app supports exact specification matching and ranks alternatives by similarity.

Future improvements include explicit user-editable requirements, authenticated syncing, SQLite migrations, and live catalog ingestion from authorized data feeds.

See [LEARNING.md](LEARNING.md) for a walkthrough of the actual implementation.
