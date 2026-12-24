import json
import logging
from typing import Literal


def log_probe(event: Literal["health", "ready"], level: str) -> None:
    logger = logging.getLogger("intelligence")
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
        logger.propagate = False
    logger.setLevel(level)
    logger.info(json.dumps({"event": event, "level": "INFO"}))
