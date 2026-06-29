import meilisearch
from meilisearch.errors import MeilisearchApiError

from app.config import settings


class StoreError(RuntimeError):
    """Raised when a Meilisearch task does not succeed."""


class Store:
    """Stores documents and their embeddings in Meilisearch."""

    def __init__(
        self,
        host: str = settings.meili_host,
        master_key: str = settings.meili_master_key,
        index: str = settings.meili_index,
        embedder: str = settings.meili_embedder,
        dimensions: int = settings.embedding_dimensions,
        timeout: int = settings.meili_timeout,
    ) -> None:
        self._client = meilisearch.Client(host, master_key, timeout=timeout)
        self._index_uid = index
        self._embedder = embedder
        self._dimensions = dimensions
        self._timeout_ms = timeout * 1000

    def _wait(self, task_uid: int) -> None:
        task = self._client.wait_for_task(task_uid, timeout_in_ms=self._timeout_ms)
        if task.status != "succeeded":
            raise StoreError(f"Meilisearch task {task_uid} {task.status}: {task.error}")

    def ensure_setup(self) -> None:
        """Idempotently create the index and configure the user-provided embedder."""
        try:
            self._client.get_index(self._index_uid)
        except MeilisearchApiError:
            task = self._client.create_index(self._index_uid, {"primaryKey": "id"})
            self._wait(task.task_uid)

        task = self._client.index(self._index_uid).update_embedders(
            {
                self._embedder: {
                    "source": "userProvided",
                    "dimensions": self._dimensions,
                }
            }
        )
        self._wait(task.task_uid)

    def add_document(self, doc_id: str, content: str, embedding: list[float]) -> None:
        task = self._client.index(self._index_uid).add_documents(
            [
                {
                    "id": doc_id,
                    "content": content,
                    "_vectors": {self._embedder: embedding},
                }
            ]
        )
        self._wait(task.task_uid)
