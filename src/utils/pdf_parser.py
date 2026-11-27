"""PDF text extraction utilities for resumes and LinkedIn PDF profile exports."""

from __future__ import annotations

from io import BytesIO
from typing import BinaryIO

from pypdf import PdfReader


def extract_text_from_pdf(file_obj: bytes | BinaryIO) -> str:
    """Extract and normalize text from a PDF file or bytes buffer."""
    stream = BytesIO(file_obj) if isinstance(file_obj, (bytes, bytearray)) else file_obj
    reader = PdfReader(stream)
    pages_text: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages_text.append(text.strip())
    return "\n\n".join(pages_text)
