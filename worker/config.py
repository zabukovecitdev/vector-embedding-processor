import os


BROKER_URL = os.getenv(
    "CELERY_BROKER_URL",
    os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672//"),
)

RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "rpc://")

QUEUE_NAME = os.getenv("QUEUE_NAME", "content.index")
