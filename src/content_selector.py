from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.config import AppConfig
from src.pdf_extractor import PDFExtractionError, extract_relevant_content
from src.pdf_reader import extract_page_text, open_pdf
from src.pdf_toc_extractor import TOCEntry, TOCExtractionError, extract_toc_entries
from src.toc_matcher import match_toc_entry


@dataclass(slots=True)
class SelectedContent:
    text: str
    source_strategy: str
    page_start: int | None
    page_end: int | None
    match_score: float | None
    toc_title: str | None


class ContentSelectionError(PDFExtractionError):
    """Raised when no usable content can be selected from a PDF."""


def select_content(
    pdf_path: Path,
    discipline: str,
    topic: str,
    config: AppConfig,
) -> SelectedContent:
    if config.content_selection_mode == "toc_only":
        return _select_toc_only(pdf_path, config)
    if config.content_selection_mode == "toc_required":
        return _select_from_toc(pdf_path, discipline, topic, config)
    return _select_with_fallback(pdf_path, topic)


def _select_toc_only(pdf_path: Path, config: AppConfig) -> SelectedContent:
    try:
        entries = extract_toc_entries(pdf_path, max_scan_pages=config.toc_max_scan_pages)
    except TOCExtractionError as exc:
        raise ContentSelectionError(str(exc)) from exc

    toc_text = _render_toc_text(entries)
    if not toc_text.strip():
        raise ContentSelectionError(f"No usable TOC text extracted from '{pdf_path.name}'.")

    return SelectedContent(
        text=toc_text[: config.max_source_chars],
        source_strategy="toc_only",
        page_start=None,
        page_end=None,
        match_score=None,
        toc_title="FULL_TOC",
    )


def _select_from_toc(
    pdf_path: Path,
    discipline: str,
    topic: str,
    config: AppConfig,
) -> SelectedContent:
    try:
        entries = extract_toc_entries(pdf_path, max_scan_pages=config.toc_max_scan_pages)
    except TOCExtractionError as exc:
        raise ContentSelectionError(str(exc)) from exc

    match = match_toc_entry(
        entries=entries,
        discipline=discipline,
        topic=topic,
        max_section_pages=config.toc_max_section_pages,
        min_match_score=config.toc_min_match_score,
    )
    if match is None:
        raise ContentSelectionError(
            f"No TOC section matched topic '{topic}' with minimum score {config.toc_min_match_score:.2f}."
        )

    section_text = _extract_page_range(
        pdf_path=pdf_path,
        page_start=match.entry.page_start,
        page_end=match.page_end,
        max_chars=config.max_source_chars,
    )
    if not section_text.strip():
        raise ContentSelectionError(
            f"TOC section '{match.entry.title}' produced no usable text in '{pdf_path.name}'."
        )

    return SelectedContent(
        text=section_text,
        source_strategy="toc_required",
        page_start=match.entry.page_start,
        page_end=match.page_end,
        match_score=match.score,
        toc_title=match.entry.title,
    )


def _select_with_fallback(pdf_path: Path, topic: str) -> SelectedContent:
    text = extract_relevant_content(pdf_path, topic)
    if not text.strip():
        raise ContentSelectionError(f"No usable content extracted for topic '{topic}'.")
    return SelectedContent(
        text=text,
        source_strategy="snippet_fallback",
        page_start=None,
        page_end=None,
        match_score=None,
        toc_title=None,
    )


def _extract_page_range(pdf_path: Path, page_start: int, page_end: int, max_chars: int) -> str:
    reader = open_pdf(pdf_path)
    total_pages = len(reader.pages)
    safe_start = max(1, min(page_start, total_pages))
    safe_end = max(safe_start, min(page_end, total_pages))

    chunks: list[str] = []
    current_length = 0
    for page_number in range(safe_start, safe_end + 1):
        page_text = extract_page_text(reader, page_number).strip()
        if not page_text:
            continue

        entry = f"[Page {page_number}]\n{page_text}"
        next_length = current_length + len(entry)
        if next_length > max_chars:
            remaining = max_chars - current_length
            if remaining > 0:
                chunks.append(entry[:remaining])
            break

        chunks.append(entry)
        current_length = next_length

    return "\n\n".join(chunks)


def _render_toc_text(entries: list[TOCEntry]) -> str:
    lines = ["[TOC]"]
    for entry in entries:
        lines.append(f"- {entry.title} -> pagina {entry.page_start}")
    return "\n".join(lines)
