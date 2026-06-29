---
title: "ContentIndexer — Step One: Consumer-Only Indexing Pipeline"
status: ready-for-agent
tracker: local-markdown
---

# ContentIndexer — Step One: Consumer-Only Indexing Pipeline

## Problem Statement

I have a content-indexing service that has grown more complicated than the job it
actually needs to do right now. It bundles an HTTP API, a publish path, a semantic
search endpoint, a Celery-era worker, and two hand-rolled HTTP clients. I'm new to
Python, and I want a codebase I can read top-to-bottom and understand. What I
actually need first is a single, simple background worker: it reads JSON jobs off a
queue, turns the text into an embedding, and stores it for later search. Everything
else is noise for this step and makes the project harder to learn from and maintain.

## Solution

Strip ContentIndexer down to a single consumer process. When the app runs, it
connects to RabbitMQ and consumes JSON messages from the `content.index` queue. Each
message is validated into a strongly typed `{id, content}` object. The `content` is
sent to the Ollama embedding model, and the resulting vector — together with the `id`
and the original `content` — is written to Meilisearch as a document. There is no
HTTP API, no publish path, and no search endpoint in this step; those return in a
later step. The worker is deliberately crash-only: on any unexpected failure it dies
and is restarted by its supervisor, and because messages are only acknowledged after a
successful store, RabbitMQ redelivers anything that was in flight. The hand-rolled
HTTP clients are replaced by the official `ollama` and `meilisearch` SDKs so there is
less code to read and maintain.

## User Stories

1. As an operator, I want to start the app with a single command and have it begin consuming indexing jobs, so that I don't have to run or coordinate multiple processes.
2. As an operator, I want the worker to be the only application process, so that the system is simple to reason about and deploy.
3. As an operator, I want the worker to connect to RabbitMQ on startup and consume from the `content.index` queue, so that queued content gets indexed without manual intervention.
4. As an operator, I want the worker to declare the `content.index` queue as durable on startup, so that the queue and its messages survive a broker restart.
5. As an operator, I want the worker to prefetch only one message at a time, so that work is dispatched fairly and the worker never holds more than it is actively processing.
6. As an operator, I want the Meilisearch index and embedder to be set up once when the worker starts, so that misconfiguration surfaces immediately at boot rather than on the first message.
7. As an operator, I want the worker to fail fast and exit if Meilisearch cannot be reached or configured at startup, so that a broken deployment is obvious and the supervisor can restart it.
8. As an operator, I want the worker to be restarted automatically by Docker when it crashes, so that transient outages (broker restart, Meilisearch hiccup) recover without me intervening.
9. As an operator, I want a message to be acknowledged only after it has been successfully embedded and stored, so that nothing is silently lost when the worker crashes mid-processing.
10. As an operator, I want an in-flight message to be redelivered after a crash, so that the pipeline gives at-least-once delivery without any explicit retry code.
11. As an operator, I want malformed messages to be dropped and logged rather than retried forever, so that a single bad message cannot wedge the queue in a poison-message loop.
12. As an operator, I want a clear log line whenever a malformed message is dropped, so that I can see when bad input is arriving and investigate the producer.
13. As an operator, I want to configure the broker URL, queue name, Meilisearch connection, embedder settings, and Ollama connection via environment variables, so that the same image runs in Docker and on my machine without code changes.
14. As an operator, I want to optionally point the app at a local `.env` file, so that running the worker outside Docker for development is convenient.
15. As an operator, I want the worker to run inside Docker Compose alongside RabbitMQ, Meilisearch, and Ollama, so that I can bring up the whole stack with one command.
16. As an operator, I want the embedding model to be pulled automatically when the stack starts, so that the first message can be embedded without a manual model download.
17. As a content producer (a future API or external system), I want to publish a JSON message containing an `id` and `content` to the `content.index` queue, so that my content gets embedded and indexed.
18. As a content producer, I want the consumer to accept any well-formed `{id, content}` JSON message, so that I don't have to match an over-specific schema.
19. As a content producer, I want the consumer to ignore unknown extra fields in my message, so that I can evolve the message shape later without breaking the consumer.
20. As a content producer, I want my message to be rejected if `content` is shorter than three characters, so that I get fast feedback that near-empty content is not indexable.
21. As a content producer, I want my message to be rejected if `id` contains characters Meilisearch cannot use as a primary key, so that a bad identifier is caught up front instead of poison-looping the worker.
22. As a content producer, I want human-readable ids like `bread-1`, numeric ids like `42`, and UUIDs to all be accepted, so that I am not forced into one specific id format.
23. As a search consumer (in a future step), I want each indexed document to retain its original `id`, so that I can correlate search results back to my source content.
24. As a search consumer (in a future step), I want each indexed document to retain its original `content`, so that search results are human-readable without a second lookup.
25. As a search consumer (in a future step), I want the embedding stored against a named `userProvided` embedder, so that semantic search can use the vector I supplied.
26. As a developer new to Python, I want the codebase organized as a small, flat set of modules with one obvious responsibility each, so that I can read and understand the whole thing quickly.
27. As a developer, I want the message represented as a strongly typed Pydantic model rather than a raw dictionary, so that validation and field access are explicit and safe.
28. As a developer, I want the entire indexing pipeline reachable through a single `process(body)` function, so that the logic is testable and easy to follow.
29. As a developer, I want the RabbitMQ transport handled by `pika`, so that I can follow the most widely documented Python RabbitMQ examples when learning.
30. As a developer, I want the Ollama and Meilisearch access expressed through their official SDKs, so that I read idiomatic calls instead of hand-rolled HTTP and task-polling code.
31. As a maintainer, I want all Celery, FastAPI, and notebook artifacts removed, so that the repository contains only what the running app needs.
32. As a maintainer, I want the dependency list trimmed to exactly what the consumer uses, so that the build is lean and there are no misleading dependencies.
33. As a maintainer, I want the README and `.env.example` to describe only the consumer-only world, so that onboarding documentation matches reality.
34. As a maintainer, I want the future API step to remain easy to add back, so that today's simplification doesn't create tomorrow's rework.

## Implementation Decisions

**Scope.** The application is consumer-only. The HTTP API (the FastAPI app and its
health, enqueue, and search endpoints), the publish path, and the semantic search
behavior are removed for this step. They are intended to return in a later step, so
the design must not make re-adding a producer painful.

**Module layout.** The code is reorganized into a single flat `app` package with one
responsibility per module: configuration, the message model, the embedder client, the
Meilisearch store client, and the consumer entry point. The previous `worker/` and
`infrastructure/` split is collapsed. The app is launched as a runnable module.

**Message model.** Messages are modeled with a Pydantic model exposing two fields:

- `content`: minimum length 3.
- `id`: constrained to Meilisearch's primary-key character set and length — pattern `^[a-zA-Z0-9_-]{1,511}$`.

Unknown extra fields are ignored (Pydantic default), so the message shape can grow
without breaking the consumer. Validation failure is the signal for "malformed
message."

**The single seam — `process(body)`.** The whole pipeline is reachable through one
function that takes a raw message body and performs validate → embed → store. Its
contract is expressed through what escapes it:

- Returns normally → message handled; the caller acknowledges it.
- Raises a validation error (or a JSON decode error) → malformed; the caller drops it.
- Raises anything else → transient/unexpected; the caller lets it propagate.

The `pika` message callback is a thin wrapper that maps these outcomes onto transport
actions. The embedder and the store are the injected collaborators.

**RabbitMQ transport.** Uses `pika` with a synchronous `BlockingConnection`. On
startup the worker declares the `content.index` queue as durable, sets a prefetch
count of 1, and consumes with manual acknowledgement (`auto_ack=False`). A message is
acknowledged only after a successful store.

**Failure handling.**

- Malformed messages (validation/JSON-decode errors) are logged and negatively
  acknowledged **without requeue** — dropped. There is no dead-letter queue in this
  step.
- Any other failure (Ollama unreachable, Meilisearch error, broker connection drop) is
  allowed to propagate. The worker process exits and its supervisor restarts it. The
  unacknowledged message is redelivered by RabbitMQ. This crash-only posture is the
  retry mechanism — no explicit reconnect or retry code is written.

**Connection-loss policy.** No reconnection logic. A dropped broker connection crashes
the worker; the Docker `restart: unless-stopped` policy brings it back. Running the
worker by hand for development accepts that a broker blip ends the process until it is
relaunched.

**Embedder client (Ollama SDK).** Replaces the hand-rolled `http.client` embedder.
Configured with the Ollama base URL and embedding model name; returns the embedding
vector for a piece of text.

**Store client (Meilisearch SDK).** Replaces the hand-rolled `http.client` store.
Responsibilities:

- `ensure_setup()` — idempotently create the index (primary key `id`) and configure a
  `userProvided` embedder with the configured dimension count. Run once at startup,
  before consuming.
- `add_document(id, content, embedding)` — upsert a document carrying `id`, `content`,
  and the supplied vector under the named embedder.

**Meilisearch version.** The Meilisearch image is bumped to a recent `v1.x` where
vector search is generally available, so the experimental `vectorStore` feature-flag
toggle is removed from setup. Setup becomes create-index + configure-embedder only.

**Configuration.** Handled with `pydantic-settings`: a typed settings object reads
environment variables and optionally a local `.env` file. Settings cover the broker
URL, queue name, Meilisearch host/key/index/embedder/dimensions, and the Ollama
URL/model (plus optional timeouts). The previous manual host/port URL-splitting is
dropped because both SDKs take base URLs directly.

**Dependencies.** Add `pika`, `ollama`, `meilisearch`, and `pydantic-settings`; keep
`pydantic`. Remove `fastapi`, `uvicorn`, `kombu`, and `ipykernel`.

**Deletions.** Remove the API entry point, the dead domain TypedDict, the Celery Beat
schedule artifact (and gitignore it), the API REST-client scratch file, and the
exploratory notebook. The old Celery worker app and tasks modules are already removed.

**Containerization.** The worker becomes the only application service in Docker
Compose; the API service is removed. The worker's container command runs the consumer
module, retains its `restart: unless-stopped` policy, and continues to depend on
RabbitMQ, Meilisearch, and Ollama (with the one-shot model-pull container retained).
The image build copies only the `app` package, drops the HTTP port exposure, and runs
the consumer as its default command.

**Future-API contract note.** When the producer (a future API) is reintroduced, it
must declare the **same** durable `content.index` queue and publish **persistent**
messages, or RabbitMQ will raise a `PRECONDITION_FAILED` on mismatched queue
properties.

## Testing Decisions

No automated tests are written in this step — by explicit decision, correctness is
verified manually via a smoke test (enqueue a message, confirm a document with its
embedding appears in Meilisearch). The decisions below record *where* tests will
attach when they are added, so the structure built now is test-ready.

- **What makes a good test here.** Tests should exercise external behavior at the
  seam, not implementation details. They should drive `process(body)` with a raw
  message body and assert on observable outcomes: a valid message results in a single
  store call carrying the right `id`, `content`, and a vector obtained from the
  embedder; a malformed message raises a validation error (so the caller drops it); a
  downstream failure propagates (so the caller crashes and the message is redelivered).
  Tests should not assert on internal call sequencing beyond these contracts, nor reach
  into private helpers.
- **Module under test.** The single seam — the `process(body)` function — with the
  embedder and store replaced by fakes. The Pydantic message model's validation rules
  (`content` minimum length, `id` pattern, extra fields ignored) are naturally covered
  through `process` but may also be asserted directly as pure-logic checks.
- **Out of test scope at the seam.** The `pika` transport wrapper (connection, queue
  declaration, ack/nack) stays a thin untested shell; it is exercised only by the
  manual smoke test and end-to-end runs.
- **Prior art.** There are no existing tests in the repository, so the first test file
  establishes the convention: plain `pytest`, no infrastructure, fakes for the embedder
  and store. Integration tests that stand up RabbitMQ, Ollama, and Meilisearch (e.g.
  via containers) are explicitly deferred.

## Out of Scope

- The HTTP API: health check, the enqueue/publish endpoint, and any request validation
  for it.
- Semantic search: the `GET /search` behavior and the store's search method.
- The publish side of RabbitMQ (producing messages). Messages arrive from an external
  producer for this step.
- Automated tests of any kind (unit, integration, end-to-end), including container-based
  integration test infrastructure.
- A dead-letter queue or any persistent capture of dropped malformed messages beyond a
  log line.
- Reconnection / retry logic in the worker (handled by crash-and-restart).
- Batching, concurrency, or multi-worker scaling concerns (prefetch is fixed at 1).
- Authentication, authorization, rate limiting, and metrics/observability beyond basic
  logging.

## Further Notes

- The crash-only design depends on the worker always running under a supervisor that
  restarts it (Docker `restart: unless-stopped` in Compose). When run by hand during
  development, a broker blip will stop the process until it is relaunched — this is
  accepted for this step.
- Two details are intentionally left to verify against the SDKs at implementation time
  rather than pinned in this PRD: the exact shape of the Ollama embed response, and the
  exact `meilisearch` SDK calls for configuring a `userProvided` embedder and the
  `_vectors` document format on the chosen `v1.x` version. These are mechanical and do
  not change any decision above.
- This step is deliberately the first of several. The API and search capabilities are
  expected to return; the design keeps the queue contract (durable `content.index`,
  `{id, content}` messages) stable so the producer can be added back without reshaping
  the consumer.
