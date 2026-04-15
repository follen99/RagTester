"""
Document parser.
Currently supports Markdown and plain text.
Easy to extend: add a new entry to PARSERS dict.
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def parse_document(filename: str, raw_bytes: bytes) -> str:
    """
    Extract plain text from uploaded document bytes.
    Dispatches by file extension.
    """
    ext = Path(filename).suffix.lower()
    parser = PARSERS.get(ext, _parse_text)
    try:
        return parser(raw_bytes)
    except Exception as exc:
        logger.warning("Failed to parse %s with %s: %s", filename, parser.__name__, exc)
        return raw_bytes.decode("utf-8", errors="replace")


def _parse_text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")


def _parse_markdown(raw: bytes) -> str:
    # Markdown is plain text — strip any HTML tags if present
    import re
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"<[^>]+>", "", text)
    return text


def _parse_pdf(raw: bytes) -> str:
    """PDF support via pypdf (optional dependency)."""
    import io
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    except ImportError:
        raise RuntimeError("Install pypdf to support PDF files: pip install pypdf")


# Extension → parser function
PARSERS: dict[str, callable] = {
    ".md":   _parse_markdown,
    ".txt":  _parse_text,
    ".pdf":  _parse_pdf,
}

SUPPORTED_EXTENSIONS = list(PARSERS.keys())
