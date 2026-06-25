import logging
from typing import Any

from worker.app import app
from worker.handler import process
from worker.message import Message

logger = logging.getLogger(__name__)


@app.task(
    name="process_message",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=5,
)
def process_message(self: Any, body: dict[str, Any]) -> None:
    logger.info("Processing message (attempt %d)", self.request.retries + 1)
    process(Message(body=body))
