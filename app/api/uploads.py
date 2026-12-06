import asyncio
import re
import secrets
import zipfile
from io import BytesIO
from pathlib import Path

from docx import Document
from fastapi import HTTPException, Request, status


MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_UNPACKED_SIZE = 100 * 1024 * 1024
MAX_ENTRIES = 2000
REQUIRED_PARTS = ("[Content_Types].xml", "word/document.xml")

MAX_NAME_LENGTH = 150
_FORBIDDEN = re.compile(r'[/\\:*?"<>|]')


def _unprocessable(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)


def check_name(filename: str) -> None:
    if (
        len(filename) > MAX_NAME_LENGTH
        or not filename.lower().endswith(".docx")
        or filename.startswith((".", " "))
        or _FORBIDDEN.search(filename)
        or not filename.isprintable()
        or Path(filename).name != filename
    ):
        raise _unprocessable(f'Нужно имя .docx-файла до {MAX_NAME_LENGTH} символов без / \\ : * ? " < > |')


async def read_body(request: Request, limit: int = MAX_FILE_SIZE) -> bytes:
    """Тело запроса не больше limit байт. Читается по частям: без Content-Length в память не попадёт лишнее."""

    content_length = request.headers.get("content-length")
    if content_length is not None and content_length.isdigit() and int(content_length) > limit:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Файл больше 10 МБ")

    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > limit:
            raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Файл больше 10 МБ")
    if not body:
        raise _unprocessable("Пустой файл")
    return bytes(body)


def _check_archive(content: bytes) -> None:
    if not content.startswith(b"PK\x03\x04"):
        raise _unprocessable("Это не docx")
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
    except zipfile.BadZipFile, zipfile.LargeZipFile:
        raise _unprocessable("Это не docx: архив повреждён") from None

    names = {entry.filename for entry in entries}
    if len(entries) > MAX_ENTRIES or sum(entry.file_size for entry in entries) > MAX_UNPACKED_SIZE:
        raise _unprocessable("docx слишком большой в распакованном виде")
    if any(entry.flag_bits & 0x1 for entry in entries):
        raise _unprocessable("docx зашифрован")
    if not all(part in names for part in REQUIRED_PARTS):
        raise _unprocessable("Это не docx: нет документа Word внутри")


def _open_docx(content: bytes) -> None:
    try:
        Document(BytesIO(content))
    except Exception:
        raise _unprocessable("docx не открывается") from None


async def check_docx(content: bytes) -> None:
    _check_archive(content)
    await asyncio.to_thread(_open_docx, content)


def save_atomic(path: Path, content: bytes) -> None:
    """Пишет во временный файл и подменяет: импорт никогда не увидит недописанный docx."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{secrets.token_hex(8)}.upload")
    try:
        temporary.write_bytes(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
