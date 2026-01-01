from __future__ import annotations

from io import BytesIO
from typing import Tuple

from pypdf import PdfReader


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> Tuple[str, int]:
    """
    Extract text from a PDF given raw bytes.
    Returns: (extracted_text, page_count)
    """
    reader = PdfReader(BytesIO(pdf_bytes))
    texts = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        texts.append(page_text)

    full_text = "\n\n".join(t.strip() for t in texts if t.strip())
    return full_text, len(reader.pages)
