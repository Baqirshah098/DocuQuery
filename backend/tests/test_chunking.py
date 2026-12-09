from app.services.embedding import local_embedding
from app.services.ingestion import DocumentIngestionService, PageText, chunk_pages


def test_chunks_preserve_exact_page_numbers_and_overlap_across_page_boundaries():
    pages = [
        PageText(page_number=1, text="ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
        PageText(page_number=2, text="abcdefghijklmnopqrstuvwxyz"),
    ]

    chunks = chunk_pages(pages, chunk_size=10, overlap=3)

    assert chunks[0].page_number == 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].content == "ABCDEFGHIJ"
    assert chunks[1].content == "HIJKLMNOPQ"
    assert all(chunk.page_number in {1, 2} for chunk in chunks)
    assert chunks[-1].page_number == 2
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_empty_pages_do_not_create_chunks():
    assert chunk_pages([PageText(page_number=1, text="")]) == []


def test_local_embedding_is_stable_and_768_dimensional():
    first = local_embedding("notice period and refund policy")
    second = local_embedding("notice period and refund policy")
    assert len(first) == 768
    assert first == second


import pytest


class PassthroughEmbedding:
    async def embed(self, texts):
        return [[0.0] * 768 for _ in texts]


@pytest.mark.asyncio
async def test_provider_ocr_text_is_chunked(monkeypatch):
    async def fake_ocr(file_bytes, mime_type, api_base, api_key, model):
        return "Scanned document text that should be searchable."

    monkeypatch.setattr("app.services.ingestion.vision_ocr_image", fake_ocr)

    service = DocumentIngestionService(PassthroughEmbedding(), ocr_api_base="https://example", ocr_api_key="test", ocr_model="vision")
    pages, chunks, embeddings = await service.ingest(b"fake-image", "png")

    assert isinstance(pages[0], PageText)
    assert chunks
    assert chunks[0].page_number == 1
    assert "Scanned document text" in chunks[0].content
    assert len(embeddings) == len(chunks)
