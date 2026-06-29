from pydantic import BaseModel, Field


class Message(BaseModel):
    """A content-indexing job consumed from the queue.

    ``id`` is constrained to Meilisearch's primary-key character set so an
    unusable identifier is rejected up front instead of failing at store time.
    """

    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,511}$")
    content: str = Field(min_length=3)
