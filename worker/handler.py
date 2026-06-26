import json

from infrastructure.http_client import OllamaEmbedderHttpClient
from worker.message import Message

_client = OllamaEmbedderHttpClient()


def process(message: Message) -> None:
    embeddings = _client.get_embeddings(json.dumps(message.body))

    print(embeddings)