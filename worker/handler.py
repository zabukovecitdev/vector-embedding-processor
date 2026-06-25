import json

from infrastructure.http_client import ModelHttpClient
from worker.message import Message


def process(message: Message) -> None:
    embeddings = ModelHttpClient.get_embeddings(json.dumps(message.body))
    data = json.loads(embeddings)
    print(data["embeddings"])