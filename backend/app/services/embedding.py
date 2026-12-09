from abc import ABC, abstractmethod
import hashlib
import math
import re

import httpx


class EmbeddingServiceError(RuntimeError):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class EmbeddingClient(ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


def local_embedding(text: str, dimensions: int = 768) -> list[float]:
    """Stable lexical fallback used when an external embedding provider is unavailable."""
    vector = [0.0] * dimensions
    tokens = re.findall(r"[\w]+", text.lower(), flags=re.UNICODE)
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:8], "big") % dimensions
        sign = 1.0 if int.from_bytes(digest[8:12], "big") & 1 == 0 else -1.0
        vector[bucket] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    if norm:
        return [value / norm for value in vector]
    return vector


class OpenAICompatibleEmbeddingClient(EmbeddingClient):
    def __init__(self, api_base: str, api_key: str, model: str, dimensions: int = 768):
        self.url = api_base.rstrip("/") + "/embeddings"
        self.api_key = api_key
        self.model = model
        self.dimensions = dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if (
            not self.api_key
            or not self.api_key.strip()
            or "YOUR_" in self.api_key.upper()
            or not self.model
            or not self.model.strip()
        ):
            raise EmbeddingServiceError(503, "Gemini embeddings are not configured. Set EMBEDDINGS_API_KEY and EMBEDDINGS_MODEL.")

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    self.url,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.model, "input": texts, "dimensions": self.dimensions},
                )
        except httpx.TimeoutException as exc:
            raise EmbeddingServiceError(504, "Gemini embeddings timed out") from exc
        except httpx.RequestError as exc:
            raise EmbeddingServiceError(502, "Could not connect to the Gemini embeddings endpoint") from exc

        if response.status_code >= 400:
            raise EmbeddingServiceError(response.status_code, f"Gemini embeddings request failed (HTTP {response.status_code})")

        try:
            data = response.json()["data"]
            if not isinstance(data, list):
                raise EmbeddingServiceError(502, "Gemini embeddings returned an invalid response")
            indexed_data = sorted(
                enumerate(data),
                key=lambda pair: pair[1].get("index", pair[0]) if isinstance(pair[1], dict) else pair[0],
            )
            vectors = [pair[1]["embedding"] for pair in indexed_data]
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbeddingServiceError(502, "Gemini embeddings returned an invalid response") from exc

        if len(vectors) != len(texts):
            raise EmbeddingServiceError(502, "Gemini embeddings returned an unexpected number of vectors")
        if any(len(vector) != self.dimensions for vector in vectors):
            actual = len(vectors[0]) if vectors else 0
            raise EmbeddingServiceError(
                500,
                f"Embedding dimension mismatch: configured {self.dimensions}, received {actual}. Update EMBEDDINGS_DIMENSIONS and the pgvector schema.",
            )
        return vectors
