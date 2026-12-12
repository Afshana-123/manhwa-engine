from typing import Protocol

from pydantic import JsonValue


class CheckpointStore(Protocol):
    def save(self, job_id: int, stage: str, state: dict[str, JsonValue]) -> None: ...

    def load(self, job_id: int, stage: str) -> dict[str, JsonValue] | None: ...
