import http.client
import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class MeilisearchConfig:
    url: str = os.getenv("MEILI_HOST", "http://localhost:7700")
    master_key: str = os.getenv("MEILI_MASTER_KEY", "masterKey")
    index: str = os.getenv("MEILI_INDEX", "content")
    embedder: str = os.getenv("MEILI_EMBEDDER", "default")
    dimensions: int = int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))
    timeout: float = float(os.getenv("MEILI_TIMEOUT", "30"))

    @property
    def host(self) -> str:
        return urlparse(self.url).hostname or "localhost"

    @property
    def port(self) -> int:
        parsed = urlparse(self.url)
        return parsed.port or (443 if parsed.scheme == "https" else 7700)


class MeilisearchError(RuntimeError):
    """Raised when Meilisearch returns an unexpected response."""


class MeilisearchClient:
    def __init__(self, config: MeilisearchConfig | None = None) -> None:
        self._config = config or MeilisearchConfig()

    def _request(
        self, method: str, path: str, body: Any | None = None
    ) -> dict[str, Any]:
        conn = http.client.HTTPConnection(
            self._config.host,
            self._config.port,
            timeout=self._config.timeout,
        )
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._config.master_key}",
        }
        try:
            conn.request(
                method,
                path,
                body=json.dumps(body) if body is not None else None,
                headers=headers,
            )
            response = conn.getresponse()
            raw = response.read().decode("utf-8")

            if response.status >= 400:
                raise MeilisearchError(
                    f"{method} {path} failed with status {response.status}: {raw}"
                )
        finally:
            conn.close()

        return json.loads(raw) if raw else {}

    def _wait_for_task(self, task_uid: int) -> None:
        deadline = time.monotonic() + self._config.timeout
        while time.monotonic() < deadline:
            task = self._request("GET", f"/tasks/{task_uid}")
            status = task.get("status")
            if status == "succeeded":
                return
            if status == "failed":
                raise MeilisearchError(f"Task {task_uid} failed: {task.get('error')}")
            time.sleep(0.2)
        raise MeilisearchError(f"Task {task_uid} did not complete in time")

    def ensure_setup(self) -> None:
        """Idempotently enable vector search, create the index and embedder."""
        self._request("PATCH", "/experimental-features", {"vectorStore": True})

        try:
            self._request(
                "POST",
                "/indexes",
                {"uid": self._config.index, "primaryKey": "id"},
            )
        except MeilisearchError:
            # Index already exists; safe to ignore.
            pass

        task = self._request(
            "PATCH",
            f"/indexes/{self._config.index}/settings/embedders",
            {
                self._config.embedder: {
                    "source": "userProvided",
                    "dimensions": self._config.dimensions,
                }
            },
        )
        if "taskUid" in task:
            self._wait_for_task(task["taskUid"])

    def add_document(
        self, doc_id: str, content: str, embedding: list[float]
    ) -> None:
        document = {
            "id": doc_id,
            "content": content,
            "_vectors": {self._config.embedder: embedding},
        }
        self._request(
            "PUT",
            f"/indexes/{self._config.index}/documents",
            [document],
        )

    def search(self, vector: list[float], limit: int = 20) -> list[dict[str, Any]]:
        result = self._request(
            "POST",
            f"/indexes/{self._config.index}/search",
            {
                "vector": vector,
                "hybrid": {"embedder": self._config.embedder, "semanticRatio": 1.0},
                "limit": limit,
                "retrieveVectors": False,
            },
        )
        return result.get("hits", [])
