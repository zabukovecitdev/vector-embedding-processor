import http.client
import json
import os
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class ModelConfig:
    model: str = os.getenv("EMBEDDING_MODEL", "batiai/qwen3-embedding:0.6b")
    url: str = os.getenv("EMBEDDING_URL", "http://localhost:11435")
    timeout: float = float(os.getenv("EMBEDDING_MODEL_TIMEOUT", "30"))

    @property
    def host(self) -> str:
        return urlparse(self.url).hostname or "localhost"

    @property
    def port(self) -> int:
        parsed = urlparse(self.url)
        return parsed.port or (443 if parsed.scheme == "https" else 11434)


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
