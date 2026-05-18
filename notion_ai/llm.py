from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_ENDPOINT = "https://inference.do-ai.run/v1/chat/completions"
DEFAULT_MODEL = "llama3.3-70b-instruct"


class DigitalOceanLLMError(RuntimeError):
    pass


def load_dotenv(path: Path | None = None) -> None:
    env_path = path or Path.cwd() / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def normalize_chat_endpoint(value: str | None) -> str:
    if not value:
        return DEFAULT_ENDPOINT

    endpoint = value.strip().rstrip("/")
    if endpoint.endswith("/chat/completions"):
        return endpoint
    if endpoint.endswith("/v1"):
        return f"{endpoint}/chat/completions"
    return f"{endpoint}/v1/chat/completions"


@dataclass(slots=True)
class DigitalOceanClient:
    api_key: str | None = None
    model: str | None = None
    endpoint: str | None = None
    timeout: int = 60

    @classmethod
    def from_environment(cls) -> "DigitalOceanClient":
        load_dotenv()
        return cls(
            api_key=(
                os.getenv("DIGITALOCEAN_LLM_API_KEY")
                or os.getenv("MODEL_ACCESS_KEY")
                or os.getenv("DIGITALOCEAN_TOKEN")
            ),
            model=os.getenv("DIGITALOCEAN_LLM_MODEL") or DEFAULT_MODEL,
            endpoint=normalize_chat_endpoint(
                os.getenv("DIGITALOCEAN_LLM_ENDPOINT")
                or os.getenv("DIGITALOCEAN_LLM_BASE_URL")
            ),
            timeout=int(os.getenv("DIGITALOCEAN_LLM_TIMEOUT", "60")),
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_completion_tokens: int = 700,
    ) -> str:
        if not self.api_key:
            raise DigitalOceanLLMError(
                "Missing API key. Set DIGITALOCEAN_LLM_API_KEY, MODEL_ACCESS_KEY, "
                "or DIGITALOCEAN_TOKEN in your environment or .env file."
            )

        payload: dict[str, Any] = {
            "model": self.model or DEFAULT_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_completion_tokens": max_completion_tokens,
        }
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint or DEFAULT_ENDPOINT,
            data=data,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:800]
            raise DigitalOceanLLMError(
                f"DigitalOcean API returned HTTP {exc.code}: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise DigitalOceanLLMError(
                f"Could not reach DigitalOcean LLM API: {exc.reason}"
            ) from exc

        try:
            parsed = json.loads(body)
            return str(parsed["choices"][0]["message"]["content"]).strip()
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise DigitalOceanLLMError(
                f"DigitalOcean API response was not in the expected format: {body[:800]}"
            ) from exc
