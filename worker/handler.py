import json
import uuid
from typing import Any

from infrastructure.http_client import OllamaEmbedderHttpClient
from infrastructure.meilisearch_client import MeilisearchClient
from worker.message import Message

_embedder = OllamaEmbedderHttpClient()
_store = MeilisearchClient()
_setup_done = False


def _ensure_store_ready() -> None:
    global _setup_done
    if not _setup_done:
        _store.ensure_setup()
        _setup_done = True


def _extract_text(body: dict[str, Any]) -> str:
    for key in ("content", "text", "input"):
        value = body.get(key)
        if isinstance(value, str) and value:
            return value
    return json.dumps(body)


def process(message: Message) -> None:
    _ensure_store_ready()

    text = _extract_text(message.body)
    embedding = _embedder.get_embeddings(text)

    doc_id = str(message.body.get("id") or uuid.uuid4().hex)
    _store.add_document(doc_id, text, embedding)
