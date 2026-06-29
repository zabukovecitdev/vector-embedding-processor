from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from pydantic import BaseModel, ConfigDict, Field

from infrastructure.http_client import OllamaEmbedderHttpClient
from infrastructure.meilisearch_client import MeilisearchClient
from worker.tasks import process_message

_embedder = OllamaEmbedderHttpClient()
_store = MeilisearchClient()


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])


class IndexRequest(BaseModel):
    """Content to index. Extra fields are accepted and stored as-is."""

    model_config = ConfigDict(
        extra="allow",
        json_schema_extra={
            "examples": [{"content": "how to bake sourdough bread"}]
        },
    )

    content: str | None = Field(
        default=None,
        description="Text to embed and index. `text` or `input` are also accepted.",
    )


class EnqueueResponse(BaseModel):
    task_id: str = Field(examples=["c2f1e9a0-1b2c-4d3e-8f90-1a2b3c4d5e6f"])


class SearchHit(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    content: str


class SearchResponse(BaseModel):
    query: str
    hits: list[SearchHit]


tags_metadata = [
    {"name": "health", "description": "Service liveness checks."},
    {"name": "indexing", "description": "Submit content to be embedded and indexed."},
    {"name": "search", "description": "Semantic similarity search over indexed content."},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    _store.ensure_setup()
    yield


app = FastAPI(
    title="ContentIndexer API",
    description=(
        "Indexes content as vector embeddings (Ollama) into Meilisearch and "
        "serves semantic similarity search."
    ),
    version="0.1.0",
    lifespan=lifespan,
    openapi_tags=tags_metadata,
)


@app.get("/", tags=["health"], summary="Health check")
def root() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post(
    "/messages",
    tags=["indexing"],
    summary="Enqueue content for indexing",
    status_code=202,
)
def enqueue_message(body: IndexRequest) -> EnqueueResponse:
    result = process_message.delay(body.model_dump(mode="json"))
    return EnqueueResponse(task_id=result.id)


@app.get(
    "/search",
    tags=["search"],
    summary="Semantic search",
    description="Embeds the query and returns the most semantically similar content.",
)
def search(
    q: str = Query(description="Free-text query.", examples=["baking with yeast"]),
    limit: int = Query(default=20, ge=1, le=100, description="Max results to return."),
) -> SearchResponse:
    vector = _embedder.get_embeddings(q)
    hits = _store.search(vector, limit=limit)
    return SearchResponse(query=q, hits=[SearchHit(**hit) for hit in hits])
