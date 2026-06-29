import json
import logging

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.spec import Basic, BasicProperties
from pydantic import ValidationError

from app.config import settings
from app.embedder import Embedder
from app.message import Message
from app.store import Store

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_embedder = Embedder()
_store = Store()


def process(body: bytes, *, embedder: Embedder = _embedder, store: Store = _store) -> None:
    """Validate a raw message body, embed its content, and store the document.

    Raises a validation/decode error for a malformed message (the caller drops
    it). Any other exception is left to propagate (the worker crashes and the
    message is redelivered).
    """
    data = json.loads(body)
    message = Message.model_validate(data)
    embedding = embedder.embed(message.content)
    logger.info(embedding)

    store.add_document(message.id, message.content, embedding)


def _on_message(
    channel: BlockingChannel,
    method: Basic.Deliver,
    _properties: BasicProperties,
    body: bytes,
) -> None:
    try:
        process(body)
    except (ValidationError, ValueError):
        logger.warning("Dropping malformed message: %r", body, exc_info=True)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        return

    channel.basic_ack(delivery_tag=method.delivery_tag)


def main() -> None:
    logger.info("Starting ContentIndexer consumer")
    _store.ensure_setup()

    connection = pika.BlockingConnection(pika.URLParameters(settings.rabbitmq_url))
    channel = connection.channel()
    channel.queue_declare(queue=settings.queue_name, durable=True)
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(
        queue=settings.queue_name,
        on_message_callback=_on_message,
        auto_ack=False,
    )

    logger.info("Consuming from queue %r", settings.queue_name)
    channel.start_consuming()


if __name__ == "__main__":
    main()
