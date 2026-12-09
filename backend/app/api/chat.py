import uuid
import httpx
import re

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.auth import get_authenticated_user_id
from app.core.config import get_settings
from app.schemas.chat import (
    ChatAskRequest,
    ChatAskResponse,
    ChatMessage,
    ChatSession,
)
from app.services.embedding import OpenAICompatibleEmbeddingClient
from app.services.llm import LLMServiceError, OpenAICompatibleLLMClient, RetrievedChunk
from app.services.supabase import SupabaseService
from app.core.file_validation import detect_format
from app.services.ingestion import DocumentIngestionService

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/ask", response_model=ChatAskResponse)
async def ask_chat(
    http_request: Request,
    request: ChatAskRequest,
    user_id: str = Depends(get_authenticated_user_id),
) -> ChatAskResponse:
    settings = get_settings()

    supabase = SupabaseService(settings)
    if request.document_id:
        await supabase.require_owned_document(str(request.document_id), user_id)

    embedding_client = OpenAICompatibleEmbeddingClient(
        settings.embeddings_api_base,
        settings.embeddings_api_key,
        settings.embeddings_model,
        settings.embeddings_dimensions,
    )
    query_embedding = (await embedding_client.embed([request.question]))[0]
    try:
        rows = await supabase.match_document_chunks(
            user_id=user_id,
            query_embedding=query_embedding,
            document_id=str(request.document_id) if request.document_id else None,
        )
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Could not retrieve document evidence (Supabase HTTP {exc.response.status_code})") from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Document retrieval timed out") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Could not connect to Supabase for document retrieval") from exc

    if not rows:
        await reindex_missing_documents(supabase, settings, user_id, str(request.document_id) if request.document_id else None)
        try:
            rows = await supabase.match_document_chunks(
                user_id=user_id,
                query_embedding=query_embedding,
                document_id=str(request.document_id) if request.document_id else None,
            )
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError):
            rows = []

    if not rows:
        indexed_rows = await supabase.get_document_chunks(
            user_id=user_id,
            document_id=str(request.document_id) if request.document_id else None,
            limit=500,
        )
        question_terms = {term.lower() for term in re.findall(r"[\w]+", request.question) if len(term) >= 4}
        lexical_rows = sorted(
            (row for row in indexed_rows if question_terms and sum(term in str(row.get("content", "")).lower() for term in question_terms) >= 1),
            key=lambda row: sum(term in str(row.get("content", "")).lower() for term in question_terms),
            reverse=True,
        )[:10]

        merged_rows: list[dict] = []
        seen_chunk_ids: set[str] = set()
        for row in [*rows, *lexical_rows]:
            chunk_id = str(row.get("id", ""))
            if chunk_id and chunk_id not in seen_chunk_ids:
                seen_chunk_ids.add(chunk_id)
                merged_rows.append(row)
        rows = merged_rows[:20]

    document_ids = list(dict.fromkeys(str(row["document_id"] ) for row in rows))
    titles = await supabase.get_document_titles(document_ids, user_id)
    chunks = [
        RetrievedChunk(
            document_id=str(row["document_id"]),
            document_title=titles.get(str(row["document_id"]), "Untitled document"),
            page_number=int(row["page_number"]),
            content=str(row["content"]),
            chunk_id=str(row["id"]),
        )
        for row in rows
        if int(row["page_number"]) >= 1
        and str(row["user_id"]) == user_id
    ]

    llm = OpenAICompatibleLLMClient(
        settings.llm_api_base,
        settings.llm_api_key,
        settings.llm_model,
        fallback_model=settings.llm_fallback_model,
    )
    try:
        answer, citations = await llm.answer(request.question, chunks)
    except LLMServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    session_id = str(request.session_id) if request.session_id else str(uuid.uuid4())
    if request.session_id:
        await supabase.require_owned_session(session_id, user_id)
    else:
        await supabase.insert_chat_session({
            "id": session_id,
            "user_id": user_id,
            "title": request.question[:120],
        })

    await supabase.insert_chat_message({
        "session_id": session_id,
        "user_id": user_id,
        "role": "user",
        "content": request.question,
        "citations_json": [],
    })
    await supabase.insert_chat_message({
        "session_id": session_id,
        "user_id": user_id,
        "role": "assistant",
        "content": answer,
        "citations_json": [citation.model_dump(mode="json") for citation in citations],
    })

    try:
        await supabase.increment_daily_question_usage(user_id, 2147483647)
    except httpx.HTTPStatusError:
        pass
    except httpx.RequestError:
        pass

    return ChatAskResponse(session_id=uuid.UUID(session_id), answer=answer, citations=citations)


@router.get("/sessions", response_model=list[ChatSession])
async def list_sessions(user_id: str = Depends(get_authenticated_user_id)) -> list[ChatSession]:
    settings = get_settings()
    rows = await SupabaseService(settings).list_chat_sessions(user_id)
    return [
        ChatSession(id=row["id"], title=row.get("title"), created_at=row["created_at"])
        for row in rows
    ]


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessage])
async def list_messages(
    session_id: uuid.UUID,
    user_id: str = Depends(get_authenticated_user_id),
) -> list[ChatMessage]:
    settings = get_settings()
    supabase = SupabaseService(settings)
    await supabase.require_owned_session(str(session_id), user_id)
    rows = await supabase.list_chat_messages(str(session_id), user_id)

    messages: list[ChatMessage] = []
    for row in rows:
        raw_citations = row.get("citations_json") or []
        if not isinstance(raw_citations, list):
            raw_citations = []
        messages.append(ChatMessage(
            id=row["id"],
            session_id=row["session_id"],
            role=row["role"],
            content=row["content"],
            citations=raw_citations,
            created_at=row["created_at"],
        ))
    return messages


async def reindex_missing_documents(supabase: SupabaseService, settings, user_id: str, document_id: str | None) -> None:
    if document_id:
        documents = [await supabase.require_owned_document(document_id, user_id)]
    else:
        documents = await supabase.get_owned_documents(user_id)

    documents = [document for document in documents if str(document.get("status", "")).lower() in {"processing", "failed", "pending"}]

    for document in documents:
        try:
            content = await supabase.download_file(str(document["storage_path"]))
            title = str(document["title"])
            file_format = str(document.get("file_type") or detect_format(title, content))
            embedding_client = OpenAICompatibleEmbeddingClient(
                settings.embeddings_api_base,
                settings.embeddings_api_key,
                settings.embeddings_model,
                settings.embeddings_dimensions,
            )
            pages, chunks, embeddings = await DocumentIngestionService(
                embedding_client,
                ocr_api_base=settings.llm_api_base,
                ocr_api_key=settings.llm_api_key,
                ocr_model=settings.llm_model,
            ).ingest(content, file_format)
            rows = [
                {
                    "document_id": str(document["id"]),
                    "user_id": user_id,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "embedding": "[" + ",".join(format(value, ".9g") for value in embedding) + "]",
                }
                for chunk, embedding in zip(chunks, embeddings, strict=True)
            ]
            await supabase.insert_chunks(rows)
            await supabase.update_document(str(document["id"]), {"status": "ready", "page_count": len(pages)}, user_id)
        except Exception:
            continue
