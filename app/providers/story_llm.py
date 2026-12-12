"""Local, bounded JSON inference. Cloud uploads require an explicitly supplied endpoint."""
import json

import httpx

from app.core.exceptions import ProviderUnavailable


class OllamaStoryProvider:
    def __init__(self, base_url: str, model: str, threads: int = 2):
        self.base_url = base_url
        self.model = model
        self.threads = threads
        self.last_metrics = {}
        self.narration_adapter_calls = 0

    def generate(self, prompt: str) -> str:
        try:
            with httpx.Client(timeout=180, trust_env=False) as client:
                response = client.post(
                    self.base_url.rstrip("/") + "/api/generate",
                    json={
                        "model": self.model, "prompt": prompt, "stream": False,
                        "format": "json", "keep_alive": 0,
                        "options": {"num_ctx": 4096, "num_predict": 768,
                                    "num_thread": self.threads, "temperature": 0, "num_gpu": 0},
                    },
                )
                response.raise_for_status()
                result = response.json()
                self.last_metrics = {
                    key: result.get(key) for key in (
                        "total_duration", "load_duration", "eval_count", "eval_duration"
                    )
                }
                json.loads(result["response"])
                return result["response"]
        except (httpx.HTTPError, ValueError, KeyError) as error:
            raise ProviderUnavailable("Local story inference failed") from error
