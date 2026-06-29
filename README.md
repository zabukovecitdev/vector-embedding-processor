# ContentIndexer

ContentIndexer is a small RabbitMQ worker that indexes text as vector embeddings for semantic search.

The worker consumes JSON messages from RabbitMQ, asks Ollama for an embedding, and stores the content plus vector in Meilisearch. This first step is consumer-only — there is no HTTP API. Messages are placed on the queue by an external producer.

## How It Works

1. An external producer publishes a JSON message (`{"id": ..., "content": ...}`) to the `content.index` queue on RabbitMQ.
2. The worker consumes the message and validates it into a strongly typed `{id, content}` object.
3. The worker calls Ollama's `/api/embed` endpoint (via the `ollama` SDK) using the configured embedding model.
4. The worker writes the document and vector into Meilisearch (via the `meilisearch` SDK).

The worker acknowledges a message only after it has been stored. Malformed messages are logged and dropped; any other failure crashes the worker, which is then restarted by its supervisor, and the unacknowledged message is redelivered.

## Requirements

- Python 3.14 or newer
- [uv](https://docs.astral.sh/uv/) for Python dependency management
- RabbitMQ running on port `5672`
- Meilisearch running on port `7700`
- Ollama running on port `11434`

The default embedding model is:

```bash
batiai/qwen3-embedding:0.6b
```

## Install Python Dependencies

From the repository root:

```bash
uv sync
```

## Start Local Services

### RabbitMQ

Install RabbitMQ with your system package manager, then start it:

```bash
sudo systemctl start rabbitmq-server
```

The application defaults to:

```bash
RABBITMQ_URL=amqp://guest:guest@localhost:5672/
QUEUE_NAME=content.index
```

### Meilisearch

Start Meilisearch in development mode with the same master key used by the app defaults:

```bash
meilisearch --env development --master-key masterKey --db-path ./meili_data
```

The application defaults to:

```bash
MEILI_HOST=http://localhost:7700
MEILI_MASTER_KEY=masterKey
MEILI_INDEX=content
MEILI_EMBEDDER=default
EMBEDDING_DIMENSIONS=1024
```

### Ollama

Start Ollama:

```bash
ollama serve
```

In another terminal, pull the embedding model:

```bash
ollama pull batiai/qwen3-embedding:0.6b
```

When running without Docker, point the embedding URL at Ollama's default local port:

```bash
export EMBEDDING_URL=http://localhost:11434
export EMBEDDING_MODEL=batiai/qwen3-embedding:0.6b
```

## Run The Worker

Start the RabbitMQ worker from the repository root:

```bash
export EMBEDDING_URL=http://localhost:11434
export EMBEDDING_MODEL=batiai/qwen3-embedding:0.6b
uv run python -m app.consumer
```

Keep this process running. It consumes queued indexing jobs and writes embedded documents to Meilisearch. The worker is crash-only: if RabbitMQ, Ollama, or Meilisearch becomes unavailable, the process exits and should be restarted by its supervisor (Docker Compose does this automatically).

## Smoke Test

With the worker running, publish a test message to the queue. Using the RabbitMQ management UI (`http://localhost:15672`, default `guest`/`guest`), publish this payload to the `content.index` queue:

```json
{"id": "bread-1", "content": "how to bake sourdough bread"}
```

The worker logs the message and writes a document to the Meilisearch `content` index. Confirm it landed:

```bash
curl -s -X POST http://localhost:7700/indexes/content/documents/fetch \
  -H "Authorization: Bearer masterKey" \
  -H "Content-Type: application/json" \
  -d '{"limit": 5}'
```

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672//` | RabbitMQ broker URL. |
| `QUEUE_NAME` | `content.index` | Queue the worker consumes from. |
| `MEILI_HOST` | `http://localhost:7700` | Meilisearch host URL. |
| `MEILI_MASTER_KEY` | `masterKey` | Meilisearch master key. |
| `MEILI_INDEX` | `content` | Meilisearch index name. |
| `MEILI_EMBEDDER` | `default` | Meilisearch embedder name for user-provided vectors. |
| `MEILI_TIMEOUT` | `30` | Meilisearch request/task timeout in seconds. |
| `EMBEDDING_URL` | `http://localhost:11434` | Ollama URL. Set to `http://localhost:11435` when running against the Docker stack's exposed port. |
| `EMBEDDING_MODEL` | `batiai/qwen3-embedding:0.6b` | Ollama embedding model. |
| `EMBEDDING_DIMENSIONS` | `1024` | Vector dimensions expected by Meilisearch. |
| `EMBEDDING_MODEL_TIMEOUT` | `30` | Ollama request timeout in seconds. |

Configuration is read from environment variables and an optional `.env` file (see `.env.example`).

## Docker Compose

The repository includes a Docker Compose setup for running the whole stack:

```bash
docker compose up --build
```

This starts the worker, RabbitMQ, Meilisearch, Ollama, and a one-shot model-pull container.
