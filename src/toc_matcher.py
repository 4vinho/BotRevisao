from __future__ import annotations

import re
from dataclasses import dataclass

from src.pdf_toc_extractor import TOCEntry
from src.text_normalizer import normalize_text, tokenize_keywords


@dataclass(slots=True)
class TOCMatch:
    entry: TOCEntry
    score: float
    page_end: int


@dataclass(slots=True)
class TOCScoredCandidate:
    entry: TOCEntry
    score: float
    page_end: int


def match_toc_entry(
    entries: list[TOCEntry],
    discipline: str,
    topic: str,
    max_section_pages: int,
    min_match_score: float,
) -> TOCMatch | None:
    candidates = rank_toc_entries(entries, discipline, topic, max_section_pages)
    if not candidates:
        return None

    best_candidate = candidates[0]
    if best_candidate.score < min_match_score:
        return None

    return TOCMatch(
        entry=best_candidate.entry,
        score=best_candidate.score,
        page_end=best_candidate.page_end,
    )


def rank_toc_entries(
    entries: list[TOCEntry],
    discipline: str,
    topic: str,
    max_section_pages: int,
) -> list[TOCScoredCandidate]:
    topic_keywords = set(tokenize_keywords(topic))
    topic_number = _extract_aula_number(topic)
    discipline_normalized = normalize_text(discipline)
    topic_without_prefix = _strip_aula_prefix(topic)
    topic_core_keywords = set(tokenize_keywords(topic_without_prefix))

    scored_entries: list[tuple[float, int, TOCEntry]] = []
    for index, entry in enumerate(entries):
        entry_normalized = normalize_text(entry.title)
        entry_keywords = set(tokenize_keywords(entry.title))

        keyword_overlap = len(topic_keywords & entry_keywords)
        keyword_score = keyword_overlap / max(1, len(topic_keywords))
        core_overlap = len(topic_core_keywords & entry_keywords)
        core_score = core_overlap / max(1, len(topic_core_keywords)) if topic_core_keywords else 0.0

        score = max(keyword_score, core_score)

        if topic_number is not None:
            if _extract_aula_number(entry.title) == topic_number:
                score += 0.45
            else:
                # If the PDF itself is already the matched aula, internal TOC entries can omit the aula number.
                score += 0.20

        if discipline_normalized and discipline_normalized in entry_normalized:
            score += 0.10

        if entry_normalized in normalize_text(topic):
            score += 0.20

        if any(marker in entry_normalized for marker in {"teoria", "conceitos gerais", "introducao", "introdução"}):
            score += 0.18

        if any(marker in entry_normalized for marker in {"questoes comentadas", "questões comentadas", "lista de questoes", "lista de questões"}):
            score -= 0.12

        scored_entries.append((score, index, entry))

    if not scored_entries:
        return []

    scored_entries.sort(key=lambda item: item[0], reverse=True)

    ranked: list[TOCScoredCandidate] = []
    for score, best_index, best_entry in scored_entries:
        next_start = None
        for candidate in entries[best_index + 1 :]:
            if candidate.page_start > best_entry.page_start:
                next_start = candidate.page_start
                break

        inferred_end = best_entry.page_start + max_section_pages - 1
        if next_start is not None:
            inferred_end = min(inferred_end, next_start - 1)

        page_end = max(best_entry.page_start, inferred_end)
        ranked.append(TOCScoredCandidate(entry=best_entry, score=score, page_end=page_end))

    return ranked


def _extract_aula_number(value: str) -> int | None:
    match = re.search(r"\baula\s+(\d+)\b", value, flags=re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1))


def _strip_aula_prefix(value: str) -> str:
    stripped = re.sub(r"^\s*aula\s+\d+\s*", "", value, flags=re.IGNORECASE)
    stripped = re.sub(r"^\([^)]*\)\s*", "", stripped)
    stripped = re.sub(r"^\s*-\s*", "", stripped)
    return stripped.strip()
