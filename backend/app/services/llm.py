from abc import ABC, abstractmethod
import asyncio
import json
import re
from typing import Any

import httpx

from app.schemas.chat import Citation


class RetrievedChunk:
    def __init__(
        self,
        document_id: str,
        document_title: str,
        page_number: int,
        content: str,
        chunk_id: str | None = None,
    ):
        self.document_id = document_id
        self.document_title = document_title
        self.page_number = page_number
        self.content = content
        self.chunk_id = chunk_id


class LLMClient(ABC):
    @abstractmethod
    async def answer(self, question: str, chunks: list[RetrievedChunk]) -> tuple[str, list[Citation]]:
        raise NotImplementedError


class OpenAICompatibleLLMClient(LLMClient):
    def __init__(
        self,
        api_base: str,
        api_key: str,
        model: str,
        fallback_model: str | None = None,
        max_retries: int = 2,
    ):
        self.url = api_base.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model
        self.fallback_model = (fallback_model or "").strip() or None
        self.max_retries = max(1, max_retries)

    async def answer(self, question: str, chunks: list[RetrievedChunk]) -> tuple[str, list[Citation]]:
        if not chunks:
            return "I could not find any retrieved document evidence to answer this question.", []
        if (
            not self.api_key
            or not self.api_key.strip()
            or "YOUR_" in self.api_key.upper()
            or not self.model
            or not self.model.strip()
        ):
            raise LLMServiceError(503, "Gemini chat is not configured. Set LLM_API_KEY and LLM_MODEL.")

        context = "\n\n".join(
            f"DOCUMENT_ID: {c.document_id}\nDOCUMENT_TITLE: {c.document_title}\n"
            f"PAGE: {c.page_number}\nCONTENT: {c.content[:900]}"
            for c in chunks
        )
        if len(context) > 12000:
            context = context[:12000].rsplit("\n", 1)[0]

        system = (
            "You are a document-grounded research assistant. Answer only from the retrieved context below. "
            "Do not use outside knowledge or infer facts that are not stated in the context. "
            "If the context does not contain enough evidence, state: 'I could not find this answer in the uploaded documents.' "
            "Use exact source page numbers and exact quotes from the retrieved context. "
            "Return a JSON object with exactly 'answer' and 'citations'. "
            "Each citation must contain 'document_id', 'document_title', 'page_number', and 'quote'. "
            "The quote must be copied exactly from the matching retrieved chunk. Never invent IDs, titles, pages, or text."
        )

        primary_response = await self._post_with_retries(
            model=self.model,
            system=system,
            question=question[:1500],
            context=context,
        )

        if primary_response is None:
            if self.fallback_model and self.fallback_model != self.model:
                fallback_response = await self._post_with_retries(
                    model=self.fallback_model,
                    system=system,
                    question=question[:1500],
                    context=context,
                    fallback=True,
                )
                if fallback_response is not None:
                    response = fallback_response
                else:
                    raise LLMServiceError(
                        503,
                        "Gemini is temporarily overloaded. Please try again shortly.",
                    )
            else:
                raise LLMServiceError(
                    503,
                    "Gemini is temporarily overloaded. Please try again shortly.",
                )
        else:
            response = primary_response

        try:
            content = response.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise LLMServiceError(502, "Gemini chat returned an invalid response") from exc

        answer = str(parsed.get("answer") or "I could not find this answer in the uploaded documents.")
        return format_grounded_citations(answer, parsed.get("citations", []), chunks)

    async def _post_with_retries(
        self,
        model: str,
        system: str,
        question: str,
        context: str,
        fallback: bool = False,
    ) -> httpx.Response | None:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                for attempt in range(self.max_retries + 1):
                    try:
                        response = await client.post(
                            self.url,
                            headers={"Authorization": f"Bearer {self.api_key}"},
                            json={
                                "model": model,
                                "response_format": {"type": "json_object"},
                                "messages": [
                                    {"role": "system", "content": system},
                                    {"role": "user", "content": f"Question: {question}\n\nRetrieved context:\n{context}"},
                                ],
                            },
                        )
                    except httpx.TimeoutException:
                        if attempt < self.max_retries:
                            await asyncio.sleep(0.35 * (attempt + 1))
                            continue
                        raise LLMServiceError(504, "Gemini chat timed out")
                    except httpx.RequestError as exc:
                        raise LLMServiceError(502, "Could not connect to the Gemini chat endpoint") from exc

                    status = response.status_code
                    transient = status == 429 or status == 503 or 500 <= status <= 599
                    if status < 400:
                        return response
                    if transient and attempt < self.max_retries:
                        await asyncio.sleep(0.35 * (attempt + 1))
                        continue
                    if status == 503:
                        if fallback:
                            return None
                        return None
                    if status == 429:
                        raise LLMServiceError(429, "Gemini chat is temporarily rate-limited. Please try again shortly.")
                    raise LLMServiceError(status, f"Gemini chat request failed (HTTP {status})")
        except httpx.TimeoutException as exc:
            raise LLMServiceError(504, "Gemini chat timed out") from exc
        return None


TypeTypeError = TypeError


def format_grounded_citations(
    answer: str,
    raw_citations: list[Any] | Any,
    chunks: list[RetrievedChunk],
) -> tuple[str, list[Citation]]:
    """Keep only citations that exactly match retrieved chunk metadata and text."""
    if not isinstance(raw_citations, list):
        raw_citations = []

    citations: list[Citation] = []
    seen: set[tuple[str, int, str]] = set()
    for raw in raw_citations:
        if not isinstance(raw, dict):
            continue
        try:
            document_id = str(raw["document_id"])
            page_number = int(raw["page_number"])
            quote = str(raw["quote"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
        if not quote:
            continue

        matches = [
            chunk for chunk in chunks
            if chunk.document_id == document_id
            and chunk.page_number == page_number
            and quote in chunk.content
        ]
        if not matches:
            continue

        chunk = matches[0]
        key = (document_id, page_number, quote)
        if key in seen:
            continue
        seen.add(key)
        citations.append(Citation(
            document_id=chunk.document_id,
            document_title=chunk.document_title,
            page_number=chunk.page_number,
            quote=quote,
        ))

    return answer, citations


def local_grounded_answer(question: str, chunks_or_raw: list[Any], chunks: list[RetrievedChunk] | None = None):
    """Answer from retrieved text without inventing content or requiring an external model."""
    if chunks is not None:
        raw_citations = chunks_or_raw
        formatted_answer, formatted_citations = format_grounded_citations(
            "Local grounded answer",
            raw_citations,
            chunks,
        )
        if formatted_citations:
            return formatted_citations[0].quote
        return "I could not find grounded evidence in the retrieved documents."

    chunks = chunks_or_raw

    stop_words = {"a", "an", "and", "are", "as", "at", "be", "for", "from", "how", "in", "is", "it", "of", "on", "or", "the", "to", "what", "when", "where", "which", "who", "why", "with", "my", "this", "that"}
    words = [word.lower() for word in re.findall(r"[\w]+", question) if word.lower() not in stop_words]

    candidates: list[tuple[int, RetrievedChunk, str]] = []
    for chunk in chunks:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", chunk.content):
            sentence = " ".join(sentence.split()).strip()
            if len(sentence) < 3:
                continue
            lowered = sentence.lower()
            score = sum(1 for word in words if word in lowered)
            if score:
                candidates.append((score, chunk, sentence[:500]))

    if not candidates:
        excerpt = " ".join(chunks[0].content.split())[:500]
        candidates = [(0, chunks[0], excerpt)]

    candidates.sort(key=lambda item: item[0], reverse=True)
    selected: list[tuple[RetrievedChunk, str]] = []
    seen_quotes: set[str] = set()
    for _score, chunk, quote in candidates:
        if quote in seen_quotes:
            continue
        seen_quotes.add(quote)
        selected.append((chunk, quote))
        if len(selected) == 3:
            break

    answer = "\n".join(f"• {quote}" for _chunk, quote in selected)
    citations = [
        Citation(document_id=chunk.document_id, document_title=chunk.document_title, page_number=chunk.page_number, quote=quote)
        for chunk, quote in selected
    ]
    return answer, citations


class LLMServiceError(RuntimeError):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
