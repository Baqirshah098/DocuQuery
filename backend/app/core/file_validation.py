import os
import re
import zipfile
from pathlib import PurePath

ALLOWED_FORMATS = {
    "pdf": ("PDF", "application/pdf"),
    "docx": ("DOCX", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "xlsx": ("XLSX", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "xls": ("XLS", "application/vnd.ms-excel"),
    "csv": ("CSV", "text/csv"),
    "png": ("Image", "image/png"),
    "jpg": ("Image", "image/jpeg"),
    "jpeg": ("Image", "image/jpeg"),
    "webp": ("Image", "image/webp"),
}


def safe_filename(filename: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", PurePath(filename).name).strip(" .")
    name = name.replace("..", "_")
    return name[:180] or "document"


def detect_format(filename: str, content: bytes) -> str:
    suffix = os.path.splitext(filename.lower())[1].lstrip(".")
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "xls"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if content.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "webp"
    if content.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(__import__("io").BytesIO(content)) as archive:
                names = set(archive.namelist())
                if "word/document.xml" in names:
                    return "docx"
                if "xl/workbook.xml" in names:
                    return "xlsx"
        except Exception:
            pass
    if suffix == "csv":
        try:
            content[:4096].decode("utf-8-sig")
            return "csv"
        except UnicodeDecodeError:
            raise ValueError("The CSV file is not valid UTF-8 text")
    raise ValueError("The file signature does not match a supported document format")
