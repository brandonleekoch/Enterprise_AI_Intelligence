import math
import os
import re
from typing import Protocol

import httpx

from intelligence.agents.schema import sha

from .models import Space


def words(text: str) -> list[str]:
    return re.findall(r"\w+(?:-\w+)*", text.casefold())


class Encoder(Protocol):
    @property
    def space(self) -> Space: ...
    def encode(self, text: str) -> tuple[tuple[float, ...], int | None]: ...


DEFAULT_SPACE = Space()


class Provider:
    def __init__(
        self,
        space: Space = DEFAULT_SPACE,
        *,
        live: bool = False,
        transport: httpx.MockTransport | None = None,
    ):
        self.space = space
        self.transport = transport
        if space.provider == "hash-test":
            if space.model != "bucket" or space.revision != "1":
                raise ValueError("unknown test space")
        elif not live or space.model == "bucket":
            raise ValueError("explicit live model required")

    def encode(self, text: str) -> tuple[tuple[float, ...], int | None]:
        s = self.space
        tokens = None
        if s.provider == "hash-test":
            vector = [0.0] * s.dimensions
            for w in words(text):
                vector[int(sha(w.encode())[:8], 16) % s.dimensions] += 1
        else:
            local = s.provider == "ollama"
            url = (
                "http://127.0.0.1:11434/api/embed"
                if local
                else "https://api.openai.com/v1/embeddings"
            )
            headers = (
                {}
                if local
                else {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}
            )
            with httpx.Client(
                timeout=15, transport=self.transport, trust_env=False
            ) as client:
                r = client.post(
                    url, headers=headers, json={"model": s.model, "input": text}
                )
                r.raise_for_status()
                raw = r.json()
            if raw["model"] != s.model:
                raise ValueError("model mismatch")
            vector = raw["embeddings"][0] if local else raw["data"][0]["embedding"]
            tokens = (
                raw.get("prompt_eval_count") if local else raw["usage"]["total_tokens"]
            )
        norm = math.hypot(*vector)
        if len(vector) != s.dimensions or not math.isfinite(norm) or not norm:
            raise ValueError("invalid embedding")
        return tuple(x / norm for x in vector), tokens
