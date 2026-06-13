from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader


class PDFExtractionError(Exception):
    """Raised when the PDF text cannot be extracted."""


def _normalize_words(text: str) -> list[str]:
    return [word for word in re.findall(r"\w+", text.casefold()) if len(word) > 2]


def _score_snippet(snippet: str, topic_terms: list[str]) -> int:
    lowered = snippet.casefold()
    return sum(lowered.count(term) for term in topic_terms)


def extract_relevant_content(pdf_path: Path, topic: str, max_snippets: int = 6, max_chars: int = 6000) -> str:
    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:  # pragma: no cover - library exceptions vary
        raise PDFExtractionError(f"Unable to open PDF: {pdf_path}") from exc

    topic_terms = _normalize_words(topic)
    if not topic_terms:
        topic_terms = [topic.casefold()]

    scored_snippets: list[tuple[int, int, str]] = []

    for page_number, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:  # pragma: no cover - library exceptions vary
            raise PDFExtractionError(f"Unable to extract text from page {page_number}.") from exc

        chunks = [chunk.strip() for chunk in re.split(r"\n\s*\n|\.\s+", page_text) if chunk.strip()]
        for chunk in chunks:
            score = _score_snippet(chunk, topic_terms)
            if score > 0:
                scored_snippets.append((score, page_number, chunk))

    if not scored_snippets:
        # Fallback: use the first pages when the topic search finds nothing explicit.
        fallback_chunks: list[str] = []
        for page_number, page in enumerate(reader.pages[:3], start=1):
            text = (page.extract_text() or "").strip()
            if text:
                fallback_chunks.append(f"[Page {page_number}]\n{text[:1500]}")
        return "\n\n".join(fallback_chunks)[:max_chars]

    scored_snippets.sort(key=lambda item: item[0], reverse=True)

    selected_chunks: list[str] = []
    current_length = 0
    for _, page_number, chunk in scored_snippets[: max_snippets * 2]:
        entry = f"[Page {page_number}]\n{chunk}"
        next_length = current_length + len(entry)
        if next_length > max_chars:
            break
        selected_chunks.append(entry)
        current_length = next_length
        if len(selected_chunks) >= max_snippets:
            break

    return "\n\n".join(selected_chunks)
