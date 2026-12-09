from app.services.llm import RetrievedChunk, format_grounded_citations, local_grounded_answer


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
