import os
import uuid

import httpx

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile

from app.core.auth import get_authenticated_user_id
from app.core.config import get_settings
from app.core.file_validation import ALLOWED_FORMATS, detect_format, safe_filename
from app.schemas.documents import DocumentUploadResponse
from app.services.embedding import EmbeddingServiceError, OpenAICompatibleEmbeddingClient
from app.services.ingestion import (
    DocumentExtractionError,
    DocumentIngestionService,
    NoTextExtractedError,
    UnsupportedDocumentError,
)
from app.services.supabase import SupabaseService

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    request: Request, file: UploadFile, user_id: str = Depends(get_authenticated_user_id)
) -> DocumentUploadResponse:
    settings = get_settings()

    original_name = safe_filename(file.filename or "document")
    suffix = os.path.splitext(original_name.lower())[1].lstrip(".")
    if suffix not in ALLOWED_FORMATS:
        raise HTTPException(status_code=415, detail="Choose a PDF, DOCX, XLSX, XLS, CSV, PNG, JPG, JPEG, or WEBP file.")

    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="This file is larger than the 25 MB limit.")
    try:
        file_format = detect_format(original_name, content)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc

    if file_format not in ALLOWED_FORMATS:
        raise HTTPException(status_code=415, detail="This file type is not supported.")

    supabase = SupabaseService(settings)
    try:
        await supabase.ensure_storage_bucket()
    except httpx.HTTPStatusError as exc:
        raise _supabase_http_error("preparing document storage", exc) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Could not connect to Supabase storage") from exc

    try:
        document_id = str(uuid.uuid4())
        storage_path = f"{user_id}/{document_id}/{original_name}"
        document = None
        try:
            try:
                await supabase.upload_file(storage_path, content, ALLOWED_FORMATS[file_format][1])
            except httpx.HTTPStatusError as exc:
                raise _supabase_http_error("uploading the file", exc) from exc
            except httpx.TimeoutException as exc:
                raise HTTPException(status_code=504, detail="Supabase storage timed out while uploading the file") from exc
            except httpx.RequestError as exc:
                raise HTTPException(status_code=502, detail="Could not connect to Supabase storage") from exc

            try:
                document = await supabase.insert_document({
                    "id": document_id,
                    "user_id": user_id,
                    "title": original_name,
                    "storage_path": storage_path,
                    "status": "processing",
                    "file_type": file_format,
                    "mime_type": ALLOWED_FORMATS[file_format][1],
                })
            except httpx.HTTPStatusError as exc:
                raise _supabase_http_error("creating the document record", exc) from exc
            except httpx.RequestError as exc:
                raise HTTPException(status_code=502, detail="Could not connect to Supabase while creating the document record") from exc

            embedding_client = OpenAICompatibleEmbeddingClient(
                settings.embeddings_api_base,
                settings.embeddings_api_key,
                settings.embeddings_model,
                settings.embeddings_dimensions,
            )
            try:
                pages, chunks, embeddings = await DocumentIngestionService(
                    embedding_client,
                    ocr_api_base=settings.llm_api_base,
                    ocr_api_key=settings.llm_api_key,
                    ocr_model=settings.llm_model,
                ).ingest(content, file_format)
            except NoTextExtractedError as exc:
                raise HTTPException(status_code=422, detail="No searchable text was found. This may be a scanned or blank file; try OCR-enabled or text-based copy.") from exc
            except (DocumentExtractionError, UnsupportedDocumentError) as exc:
                raise HTTPException(status_code=422, detail=f"Could not extract text from this file: {str(exc)}") from exc
            except EmbeddingServiceError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=f"Could not read this file: {str(exc)}") from exc
            except Exception as exc:
                raise HTTPException(status_code=422, detail="Could not extract text from this file. It may be corrupt or require OCR.") from exc

            rows = [
                {
                    "document_id": document_id,
                    "user_id": user_id,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "embedding": "[" + ",".join(format(value, ".9g") for value in embedding) + "]",
                }
                for chunk, embedding in zip(chunks, embeddings, strict=True)
            ]
            try:
                await supabase.insert_chunks(rows)
                await supabase.update_document(document_id, {"status": "ready", "page_count": len(pages)}, user_id)
                await supabase.increment_usage(user_id, 2147483647)
            except httpx.HTTPStatusError as exc:
                raise _supabase_http_error("indexing the document", exc) from exc
            except httpx.TimeoutException as exc:
                raise HTTPException(status_code=504, detail="Supabase timed out while indexing the document") from exc
            except httpx.RequestError as exc:
                raise HTTPException(status_code=502, detail="Could not connect to Supabase while indexing the document") from exc

            return DocumentUploadResponse(
                id=uuid.UUID(document_id),
                status="ready",
                title=document["title"],
                page_count=len(pages),
            )
        except HTTPException:
            await _cleanup_failed_upload(supabase, document_id, storage_path, user_id)
            raise
        except Exception as exc:
            await _cleanup_failed_upload(supabase, document_id, storage_path, user_id)
            raise HTTPException(status_code=500, detail="The upload failed unexpectedly while processing the file") from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="The upload failed unexpectedly") from exc


async def _cleanup_failed_upload(supabase: SupabaseService, document_id: str, storage_path: str, user_id: str) -> None:
    try:
        await supabase.update_document(document_id, {"status": "failed"}, user_id)
    except Exception:
        pass
    try:
        await supabase.delete_document(document_id, user_id)
    except Exception:
        pass
    try:
        await supabase.delete_file(storage_path)
    except Exception:
        pass


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID, user_id: str = Depends(get_authenticated_user_id)
) -> None:
    settings = get_settings()
    supabase = SupabaseService(settings)
    document = await supabase.require_owned_document(str(document_id), user_id)
    await supabase.delete_document(str(document_id), user_id)
    await supabase.delete_file(str(document["storage_path"]))


def _supabase_http_error(stage: str, exc: httpx.HTTPStatusError) -> HTTPException:
    status = exc.response.status_code
    if status in {401, 403}:
        return HTTPException(status_code=502, detail=f"Supabase rejected credentials while {stage}")
    if status == 404:
        return HTTPException(status_code=502, detail=f"Supabase table or storage bucket was not found while {stage}")
    if status == 409:
        return HTTPException(status_code=409, detail="A document with this identifier already exists")
    if status == 413:
        return HTTPException(status_code=413, detail="Supabase rejected the file as too large")
    if status >= 500:
        return HTTPException(status_code=502, detail=f"Supabase service failed while {stage}")
    return HTTPException(status_code=502, detail=f"Supabase rejected the request while {stage} (HTTP {status})")
