"""Explicit Gemini decision, action, observation, and feedback loop."""

import json
from time import monotonic

from app.agent.gemini_client import AgentError, function_results, prepare_messages
from app.agent.guardrails import Evidence, parse_answer
from app.utils.timer import elapsed_ms


async def run_agent(settings, gateway, history, metrics, emit, execute, validate):
    messages = prepare_messages(history)
    evidence = Evidence()
    seen = set()

    for iteration in range(1, settings.max_agent_iterations + 1):
        metrics.total_iterations = iteration
        emit("model_requested", iteration=iteration)
        start = monotonic()
        turn = await gateway.generate(messages)
        for field in ("input_tokens", "output_tokens"):
            count = getattr(turn, field)
            if count is not None:
                setattr(metrics, field, (getattr(metrics, field) or 0) + count)
        emit("model_completed", iteration=iteration, duration_ms=elapsed_ms(start),
             input_tokens=metrics.input_tokens, output_tokens=metrics.output_tokens)
        messages.append(turn.content)
        if not turn.calls:
            return await validate(parse_answer(turn.text), evidence)

        observations = []
        for call in turn.calls:
            if metrics.total_tool_calls >= settings.max_tool_calls:
                raise AgentError("The agent reached its tool-call limit. Try a narrower request.")
            arguments = call.args or {}
            name = call.name or ""
            fingerprint = (name, json.dumps(arguments, sort_keys=True))
            if fingerprint in seen:
                raise AgentError("The agent repeated an identical catalog request. Try rephrasing your question.")
            seen.add(fingerprint)
            metrics.total_tool_calls += 1
            emit("tool_selected", tool=name, tool_calls=metrics.total_tool_calls)
            emit("tool_started", tool=name)
            outcome = await execute(name, arguments)
            observations.append((call, outcome.result))
            if outcome.status == "completed":
                evidence.observe(name, arguments, outcome.result)
                emit("tool_completed", tool=name, duration_ms=outcome.execution_time_ms,
                     product_count=len(outcome.result.get("products", [])))
            else:
                emit("tool_failed", tool=name, duration_ms=outcome.execution_time_ms,
                     message=outcome.result["error"])
        messages.append(function_results(observations))

    raise AgentError("The agent reached its iteration limit. Try a narrower request.")
