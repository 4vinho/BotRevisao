from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from src.pdf_extractor import PDFExtractionError
from src.pdf_reader import extract_page_text, open_pdf


TOC_LINE_PATTERN = re.compile(
    r"^(?P<title>.+?)\s?(?:\.{2,}|\s\.{2,}\s|\s{2,})(?P<page>\d{1,4})$"
)
TOC_ENTRY_AFTER_DOTS_PATTERN = re.compile(
    r"^(?P<title>(?:\d+\)\s*)?.+?)\s+(?P<page>\d{1,4})$"
)
DOT_RUN_PATTERN = re.compile(r"\.{7,}")


@dataclass(slots=True)
class TOCEntry:
    title: str
    page_start: int
    source_page: int


class TOCExtractionError(PDFExtractionError):
    """Raised when a usable table of contents cannot be extracted."""


def extract_toc_entries(pdf_path: Path, max_scan_pages: int = 12) -> list[TOCEntry]:
    reader = open_pdf(pdf_path)
    page_limit = min(max_scan_pages, len(reader.pages))

    entries: list[TOCEntry] = []
    for source_page in range(1, page_limit + 1):
        page_text = extract_page_text(reader, source_page)
        page_entries = _extract_entries_from_text(page_text, source_page)
        if len(page_entries) >= 2:
            entries.extend(page_entries)

    deduped = _dedupe_entries(entries)
    if not deduped:
        raise TOCExtractionError(f"No usable table of contents found in '{pdf_path.name}'.")
    return deduped


def _extract_entries_from_text(page_text: str, source_page: int) -> list[TOCEntry]:
    if DOT_RUN_PATTERN.search(page_text):
        return _extract_entries_from_toc_page(page_text, source_page)

    entries: list[TOCEntry] = []
    for raw_line in page_text.splitlines():
        line = " ".join(raw_line.split()).strip(" .")
        if not line:
            continue

        match = TOC_LINE_PATTERN.match(line)
        if not match:
            continue

        title = match.group("title").strip(" .")
        page_number = int(match.group("page"))
        if not title or page_number <= 0:
            continue

        entries.append(TOCEntry(title=title, page_start=page_number, source_page=source_page))
    return entries


def _extract_entries_from_toc_page(page_text: str, source_page: int) -> list[TOCEntry]:
    entries: list[TOCEntry] = []
    lines = [" ".join(raw_line.split()).strip() for raw_line in page_text.splitlines()]

    for line in lines:
        if not line or DOT_RUN_PATTERN.fullmatch(line):
            continue

        if line.casefold() in {"indice", "índice"}:
            continue

        match = TOC_ENTRY_AFTER_DOTS_PATTERN.match(line)
        if not match:
            continue

        title = match.group("title").strip(" .")
        page_number = int(match.group("page"))
        if not title or page_number <= 0:
            continue

        if _looks_like_noise(title):
            continue

        entries.append(TOCEntry(title=title, page_start=page_number, source_page=source_page))

    return entries


def _looks_like_noise(title: str) -> bool:
    normalized = title.casefold()
    if "www." in normalized:
        return True
    if "estrategiaconcursos" in normalized:
        return True
    if "petrobras" in normalized and "aula" not in normalized:
        return True
    if normalized.isdigit():
        return True
    return False


def _dedupe_entries(entries: list[TOCEntry]) -> list[TOCEntry]:
    unique: list[TOCEntry] = []
    seen: set[tuple[str, int]] = set()
    for entry in sorted(entries, key=lambda item: (item.page_start, item.title.casefold())):
        key = (entry.title.casefold(), entry.page_start)
        if key in seen:
            continue
        seen.add(key)
        unique.append(entry)
    return unique
