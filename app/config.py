from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, read from environment variables (and an optional .env file)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # RabbitMQ
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    queue_name: str = "content.index"

    # Meilisearch
    meili_host: str = "http://localhost:7700"
    meili_master_key: str = "masterKey"
    meili_index: str = "content"
    meili_embedder: str = "default"
    meili_timeout: int = 30

    # Embeddings (Ollama)
    embedding_url: str = "http://localhost:11435"
    embedding_model: str = "batiai/qwen3-embedding:0.6b"
    embedding_dimensions: int = 1024
    embedding_model_timeout: int = 30


settings = Settings()
