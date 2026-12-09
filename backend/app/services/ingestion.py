from dataclasses import dataclass
from io import BytesIO, StringIO
import os

import pandas as pd
from PIL import Image
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
import pytesseract
import pymupdf

from app.services.embedding import EmbeddingClient


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class TextChunk:
    page_number: int
    chunk_index: int
    content: str


class DocumentExtractionError(ValueError):
    """Base type for document text extraction failures."""


class NoTextExtractedError(DocumentExtractionError):
    """The file was readable but contained no searchable text."""


class UnsupportedDocumentError(DocumentExtractionError):
    """The file format cannot be ingested."""


def extract_pdf_pages(file_bytes: bytes) -> list[PageText]:
    reader = PdfReader(BytesIO(file_bytes))
    pages: list[PageText] = []
    ocr_document = pymupdf.open(stream=file_bytes, filetype="pdf")

    if os.path.exists(r"C:\Program Files\Tesseract-OCR\tesseract.exe"):
        pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    for index, (page, ocr_page) in enumerate(zip(reader.pages, ocr_document, strict=False), start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            try:
                pix = ocr_page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                text = pytesseract.image_to_string(image).strip()
            except Exception:
                text = ""
        pages.append(PageText(page_number=index, text=text))
    ocr_document.close()
    return pages


def extract_docx_pages(file_bytes: bytes) -> list[PageText]:
    document = Document(BytesIO(file_bytes))
    sections: list[str] = []
    current: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            if current:
                sections.append("\n".join(current))
                current = []
        else:
            current.append(text)
    if current:
        sections.append("\n".join(current))
    if not sections:
        sections = [table_text(table) for table in document.tables if table_text(table)]
    return [PageText(page_number=index, text=text) for index, text in enumerate(sections or [""], start=1)]


def table_text(table) -> str:
    return "\n".join(" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows)


def extract_excel_pages(file_bytes: bytes, suffix: str) -> list[PageText]:
    pages: list[PageText] = []
    if suffix == "csv":
        frame = pd.read_csv(StringIO(file_bytes.decode("utf-8-sig")))
        pages.append(PageText(1, frame_to_text("CSV", frame)))
        return pages

    if suffix == "xlsx":
        workbook = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        for sheet_index, worksheet in enumerate(workbook.worksheets, start=1):
            rows = [["" if value is None else str(value) for value in row] for row in worksheet.iter_rows(values_only=True)]
            pages.append(PageText(sheet_index, sheet_rows_to_text(worksheet.title, rows)))
        return pages

    frames = pd.read_excel(BytesIO(file_bytes), sheet_name=None)
    for sheet_index, (name, frame) in enumerate(frames.items(), start=1):
        pages.append(PageText(sheet_index, frame_to_text(str(name), frame)))
    return pages


def sheet_rows_to_text(sheet_name: str, rows: list[list[str]]) -> str:
    populated = [row for row in rows if any(value.strip() for value in row)]
    if not populated:
        return f"Sheet: {sheet_name}"
    headers = populated[0]
    lines = [f"Sheet: {sheet_name}", " | ".join(headers)]
    lines.extend(" | ".join(row) for row in populated[1:])
    return "\n".join(lines)


def frame_to_text(sheet_name: str, frame: pd.DataFrame) -> str:
    headers = [str(column) for column in frame.columns]
    lines = [f"Sheet: {sheet_name}", " | ".join(headers)]
    for row in frame.fillna("").itertuples(index=False, name=None):
        lines.append(" | ".join("" if value is None else str(value) for value in row))
    return "\n".join(lines)


def extract_image_text(file_bytes: bytes) -> list[PageText]:
    image = Image.open(BytesIO(file_bytes))
    image.load()
    text = pytesseract.image_to_string(image).strip()
    return [PageText(page_number=1, text=text)]


def chunk_pages(
    pages: list[PageText], chunk_size: int = 1000, overlap: int = 200
) -> list[TextChunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    chunks: list[TextChunk] = []
    for page in pages:
        text = page.text
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            content = text[start:end].strip()
            if content:
                chunks.append(TextChunk(page.page_number, len(chunks), content))
            if end == len(text):
                break
            start = end - overlap
    return chunks


class DocumentIngestionService:
    def __init__(self, embedding_client: EmbeddingClient):
        self.embedding_client = embedding_client

    async def ingest(self, file_bytes: bytes, file_format: str) -> tuple[list[PageText], list[TextChunk], list[list[float]]]:
        if file_format == "pdf":
            pages = extract_pdf_pages(file_bytes)
        elif file_format == "docx":
            pages = extract_docx_pages(file_bytes)
        elif file_format in {"xlsx", "xls", "csv"}:
            pages = extract_excel_pages(file_bytes, file_format)
        elif file_format in {"png", "jpg", "jpeg", "webp"}:
            pages = extract_image_text(file_bytes)
        else:
            raise UnsupportedDocumentError("Unsupported document format")

        chunks = chunk_pages(pages)
        if not chunks:
            raise NoTextExtractedError("No searchable text could be extracted")
        embeddings = await self.embedding_client.embed([chunk.content for chunk in chunks])
        if len(embeddings) != len(chunks):
            raise RuntimeError("Embedding count does not match chunk count")
        return pages, chunks, embeddings


class PdfIngestionService(DocumentIngestionService):
    async def ingest(self, pdf_bytes: bytes) -> tuple[list[PageText], list[TextChunk], list[list[float]]]:
        return await super().ingest(pdf_bytes, "pdf")
