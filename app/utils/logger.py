import json
import logging

logger = logging.getLogger("smartbuy")


def log(event: str, **fields) -> None:
    logger.info(json.dumps({"event": event, **fields}, default=str))
