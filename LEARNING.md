# Learn the SmartBuy AI agent

| Concept | Where to read | What the code does |
| --- | --- | --- |
| AI agent | `app/agent/loop.py`, `run_agent` | An agent uses a model to choose actions, gathers information from those actions, and uses what it learned to decide what to do next. |
| LLM call and agent loop | `app/agent/gemini_client.py`, `GeminiClient.generate`; `run_agent` | One call returns one model turn. The loop can ask again after adding new catalog evidence to the conversation. |
| Function calling | `GeminiClient.generate`, `read_turn`, `function_results` | Gemini returns a function name and arguments. The SDK exposes those fields without executing anything. The application sends a native response with the original call ID. |
| Tool | `app/agent/tool_registry.py`, `TOOLS` | A tool is an operation the program makes available. Each registry entry declares its purpose, argument shape, and Python function. |
| Tool execution | `app/agent/dispatcher.py`, `dispatch`; `app/tools/check_budget.py`, `check_budget` | The dispatcher resolves the name and validates the arguments. The budget tool loads prices and computes affordability with integer arithmetic. |
| Observation | `run_agent`, `Evidence.observe` | Each result becomes an observation. The loop sends a batch of observations to Gemini and records product IDs for subsequent verification. |
| Selecting the next action | `app/prompts/system_prompt.md`; `run_agent` | Gemini receives the available operations, conversation, and prior observations. It decides which function to call or whether to answer. |
| Stopping | `run_agent`; `ChatService.run` | A final candidate ends the loop. Limits on iterations, tool calls, repeated operations, and total time end stalled requests. |
| Memory | `app/agent/memory.py`, `recent_messages`; `ChatService.begin` | Recent SQLite messages and verified IDs are replayed in chronological order. A conversation reservation prevents simultaneous turns from interleaving. |
| Guardrails | `app/agent/guardrails.py`, `verify_answer`; `app/services/conversation_service.py`, `owned` | Product cards require observed IDs and database checks. Conversation lookups require the current session. |
| Argument validation | `app/schemas/tools.py`, `Arguments`, `Search`, and `Budget`; `dispatch` | Pydantic rejects unknown fields and enforces data types and bounds before the dispatcher calls a tool. |
| Server-sent events | `app/api/chat.py`, `stream_chat`; `app/static/js/stream.js`, `readEvents` | The server sends event frames over one HTTP response. The browser buffers partial frames, parses complete JSON payloads, and updates the activity panel. |
| Metrics | `app/utils/timer.py`, `elapsed_ms`; `run_agent`; `ChatService.finish` | A monotonic clock measures duration. The loop counts iterations and tool calls, adds token counts supplied by Gemini, and stores the final summary. Missing usage appears as a dash in the dashboard. |

Official references

- [Gemini function calling](https://ai.google.dev/gemini-api/docs/function-calling)
- [Google Gen AI Python SDK](https://googleapis.github.io/python-genai/)
- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini API keys](https://aistudio.google.com/apikey)
