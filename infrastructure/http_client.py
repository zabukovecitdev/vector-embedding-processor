import http.client
import json
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelConfig:
    model: str = "batiai/qwen3-embedding:0.6b"
    host: str = os.getenv("EMBEDDING_MODEL_URL", "localhost")
    port: int = int(os.getenv("EMBEDDING_MODEL_PORT", "11435"))
    timeout: float = float(os.getenv("EMBEDDING_MODEL_TIMEOUT", "30"))


class EmbeddingError(RuntimeError):
    """Raised when the embedding model returns an unexpected response."""


class OllamaEmbedderHttpClient:
    def __init__(self, config: ModelConfig | None = None) -> None:
        self._config = config or ModelConfig()

    def get_embeddings(self, text: str = "") -> list[float]:
        payload = {"model": self._config.model, "input": text}

        conn = http.client.HTTPConnection(
            self._config.host,
            self._config.port,
            timeout=self._config.timeout,
        )
        try:
            conn.request(
                "POST",
                "/api/embed",
                body=json.dumps(payload),
                headers={"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            raw = response.read().decode("utf-8")

            if response.status != 200:
                raise EmbeddingError(
                    f"Embedding request failed with status {response.status}: {raw}"
                )
        finally:
            conn.close()

        try:
            data = json.loads(raw)
            return data["embeddings"][0]
        except (json.JSONDecodeError, KeyError, IndexError) as exc:
            raise EmbeddingError(f"Unexpected embedding response: {raw}") from exc
