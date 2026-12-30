"""Logging setup. Only the `api` logger is configured, so uvicorn's own logging is left alone."""

import logging


def configure_logging(level):
    logger = logging.getLogger("api")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
