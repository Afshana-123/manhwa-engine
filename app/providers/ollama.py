import httpx

from app.core.exceptions import ProviderUnavailable


class OllamaConnection:
    """Read-only connectivity probe for the configured Ollama service."""

    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url
        self.transport = transport

    def models(self) -> list[str]:
        try:
            with httpx.Client(
                base_url=self.base_url, timeout=2, transport=self.transport, trust_env=False
            ) as client:
                response = client.get("/api/tags")
                response.raise_for_status()
                return [entry["name"] for entry in response.json()["models"]]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ProviderUnavailable("Ollama model listing unavailable") from exc
