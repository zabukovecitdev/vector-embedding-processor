from ollama import Client

from app.config import settings


class Embedder:
    """Turns text into an embedding vector using an Ollama model."""

    def __init__(
        self,
        host: str = settings.embedding_url,
        model: str = settings.embedding_model,
        timeout: int = settings.embedding_model_timeout,
    ) -> None:
        self._client = Client(host=host, timeout=timeout)
        self._model = model

    def embed(self, text: str) -> list[float]:
        response = self._client.embed(model=self._model, input=text)
        return list(response.embeddings[0])
