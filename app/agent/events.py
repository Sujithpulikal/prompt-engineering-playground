from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class RunEvent(BaseModel):
    run_id: str
    event_type: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data: dict[str, Any]

    def sse(self) -> str:
        return f"event: {self.event_type}\ndata: {self.model_dump_json()}\n\n"


Publisher = Callable[[RunEvent], None]


def emitter(run_id: str, publish: Publisher):
    def emit(event_type: str, **data) -> None:
        publish(RunEvent(run_id=run_id, event_type=event_type, data=data))
    return emit
