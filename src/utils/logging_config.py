"""Chỉ log trường whitelist; không chuyển raw exception/SQL/credential vào log."""
import json
import logging
from logging.handlers import RotatingFileHandler
from src.config.settings import ROOT


def configure_logging():
    import sys,os
    from pathlib import Path
    directory = Path(os.environ.get("LOCALAPPDATA",str(Path.home()))) / "EventTicketManagement/logs" if getattr(sys,"frozen",False) else ROOT / "logs"
    directory.mkdir(exist_ok=True,parents=True)
    logger = logging.getLogger("etm")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(directory / "application.jsonl", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(handler)
    # SQLAlchemy exception strings can contain SQL and bind values: do not propagate them.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.CRITICAL)


def record(action: str, outcome: str, correlation_id: str, actor_id=None, code=None):
    from datetime import datetime, timezone
    logging.getLogger("etm").info(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(), action=action,
        outcome=outcome, correlation_id=correlation_id, actor_id=actor_id, code=code), ensure_ascii=False))
