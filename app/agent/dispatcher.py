import logging
from dataclasses import dataclass
from time import monotonic

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agent.tool_registry import TOOLS
from app.database.repository import CatalogError
from app.utils.timer import elapsed_ms

logger = logging.getLogger(__name__)


@dataclass
class Execution:
    result: dict
    status: str
    execution_time_ms: int


def dispatch(session: Session, name: str, arguments: dict) -> Execution:
    start = monotonic()
    tool = TOOLS.get(name)
    try:
        if tool is None:
            raise CatalogError("Unknown tool.")
        parsed = tool.schema.model_validate(arguments)
        return Execution(tool.function(session, parsed), "completed", elapsed_ms(start))
    except ValidationError as error:
        message = "Invalid arguments: " + ", ".join(
            ("unexpected field" if issue["type"] == "extra_forbidden"
             else str(issue["loc"][0]) if issue["loc"] else "arguments")
            for issue in error.errors()
        )
    except CatalogError as error:
        message = str(error)
    except Exception as error:
        logger.warning("tool_exception tool=%s type=%s", name, type(error).__name__)
        message = "The catalog tool could not complete. Try another query."
    return Execution({"error": message}, "failed", elapsed_ms(start))
