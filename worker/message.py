from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class Message:
    body: dict[str, Any]
