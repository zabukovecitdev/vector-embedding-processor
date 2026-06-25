from typing import Any

from fastapi import FastAPI

from worker.tasks import process_message

app = FastAPI()


@app.get("/")
def root() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/messages")
def enqueue_message(body: dict[str, Any]) -> dict[str, str]:
    result = process_message.delay(body)
    return {"task_id": result.id}
