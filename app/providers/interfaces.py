from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str: ...


@dataclass(frozen=True)
class VoiceRequest:
    text: str
    voice_id: str


@runtime_checkable
class TTSProvider(Protocol):
    def synthesize(self, request: VoiceRequest, destination: Path) -> Path: ...


@runtime_checkable
class StorageProvider(Protocol):
    def put(self, key: str, source: Path) -> None: ...

    def get(self, key: str, destination: Path) -> Path: ...
