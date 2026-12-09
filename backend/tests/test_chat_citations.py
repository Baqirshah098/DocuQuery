import httpx
import pytest

from app.services.llm import (
    LLMServiceError,
    OpenAICompatibleLLMClient,
    RetrievedChunk,
    format_grounded_citations,
    local_grounded_answer,
)


class StubResponse:
    def __init__(self, status_code: int, payload: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_citation_formatter_keeps_only_exact_retrieved_text():
    chunks = [
        RetrievedChunk(
            document_id="11111111-1111-1111-1111-111111111111",
            document_title="Contract",
            page_number=3,
            content="The notice period is thirty days.",
        )
    ]

    answer, citations = format_grounded_citations(
        "The notice period is thirty days.",
        [{
            "document_id": "11111111-1111-1111-1111-111111111111",
            "document_title": "Fake title",
            "page_number": 3,
            "quote": "The notice period is thirty days.",
        }, {
            "document_id": "11111111-1111-1111-1111-111111111111",
            "page_number": 4,
            "quote": "Invented page content.",
        }],
        chunks,
    )

    assert answer == "The notice period is thirty days."
    assert len(citations) == 1
    assert citations[0].document_title == "Contract"
    assert citations[0].page_number == 3
    assert citations[0].quote in chunks[0].content


def test_citation_formatter_rejects_unretrieved_quote_and_deduplicates():
    document_id = "22222222-2222-2222-2222-222222222222"
    chunks = [RetrievedChunk(document_id, "Guide", 1, "A retrieval quote.")]
    raw = [
        {"document_id": document_id, "page_number": 1, "quote": "A retrieval quote."},
        {"document_id": document_id, "page_number": 1, "quote": "A retrieval quote."},
        {"document_id": document_id, "page_number": 1, "quote": "Made up."},
    ]

    _, citations = format_grounded_citations("Answer", raw, chunks)

    assert len(citations) == 1


def test_local_grounded_answer():
    chunks = [
        RetrievedChunk(
            document_id="33333333-3333-3333-3333-333333333333",
            document_title="Local Guide",
            page_number=1,
            content="Local information not to be cited.",
        )
    ]

    answer = local_grounded_answer(
        "What is the local info?",
        [{
            "document_id": "33333333-3333-3333-3333-333333333333",
            "page_number": 1,
            "quote": "Local information not to be cited.",
        }],
        chunks,
    )

    assert answer == "Local information not to be cited."


def test_local_grounded_answer_uses_only_retrieved_sentences():
    chunk = RetrievedChunk(
        "33333333-3333-3333-3333-333333333333",
        "Policy",
        2,
        "The notice period is thirty days. Refunds require written approval.",
    )

    answer, citations = local_grounded_answer("What is the notice period?", [chunk])

    assert "notice period" in answer.lower()
    assert len(citations) == 1
    assert citations[0].quote in chunk.content


@pytest.mark.asyncio
async def test_gemini_503_retries_then_uses_fallback(monkeypatch):
    statuses = [503, 503, 200]
    posted_models = []

    class StubAsyncClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False
        async def post(self, url, headers=None, json=None):
            posted_models.append(json["model"])
            status = statuses.pop(0)
            if status == 200:
                return StubResponse(200, {"choices": [{"message": {"content": '{"answer":"Fallback answer","citations":[]}'}}]})
            return StubResponse(status)

    async def no_delay(_seconds):
        return None

    monkeypatch.setattr(httpx, "AsyncClient", StubAsyncClient)
    monkeypatch.setattr("app.services.llm.asyncio.sleep", no_delay)

    client = OpenAICompatibleLLMClient("https://example.test/v1", "test-key", "primary-model", fallback_model="fallback-model", max_retries=1)
    chunk = RetrievedChunk("11111111-1111-1111-1111-111111111111", "Guide", 1, "Source text")
    answer, citations = await client.answer("What does it say?", [chunk])

    assert answer == "Fallback answer"
    assert citations == []
    assert posted_models == ["primary-model", "primary-model", "fallback-model"]


@pytest.mark.asyncio
async def test_gemini_stays_503_returns_clear_overloaded_message(monkeypatch):
    class StubAsyncClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False
        async def post(self, url, headers=None, json=None):
            return StubResponse(503)

    async def no_delay(_seconds):
        return None

    monkeypatch.setattr(httpx, "AsyncClient", StubAsyncClient)
    monkeypatch.setattr("app.services.llm.asyncio.sleep", no_delay)

    client = OpenAICompatibleLLMClient("https://example.test/v1", "test-key", "primary-model", max_retries=1)
    chunk = RetrievedChunk("11111111-1111-1111-1111-111111111111", "Guide", 1, "Source text")

    with pytest.raises(LLMServiceError) as exc_info:
        await client.answer("What does it say?", [chunk])

    assert exc_info.value.status_code == 503
    assert "temporarily overloaded" in exc_info.value.detail


@pytest.mark.asyncio
async def test_gemini_429_retries_then_succeeds(monkeypatch):
    statuses = [429, 200]

    class StubAsyncClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False
        async def post(self, url, headers=None, json=None):
            status = statuses.pop(0)
            if status == 200:
                return StubResponse(200, {"choices": [{"message": {"content": '{"answer":"Recovered answer","citations":[]}'}}]})
            return StubResponse(status)

    async def no_delay(_seconds):
        return None

    monkeypatch.setattr(httpx, "AsyncClient", StubAsyncClient)
    monkeypatch.setattr("app.services.llm.asyncio.sleep", no_delay)

    client = OpenAICompatibleLLMClient("https://example.test/v1", "test-key", "primary-model", max_retries=1)
    chunk = RetrievedChunk("11111111-1111-1111-1111-111111111111", "Guide", 1, "Source text")
    answer, citations = await client.answer("What does it say?", [chunk])

    assert answer == "Recovered answer"
    assert citations == []
