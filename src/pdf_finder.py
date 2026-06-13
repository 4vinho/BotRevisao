from __future__ import annotations

import re
from pathlib import Path


def find_pdf(base_folder: Path, pdf_name: str, discipline: str, topic: str) -> Path | None:
    if not base_folder.exists():
        return None

    target_name = pdf_name.casefold()
    for path in base_folder.rglob("*"):
        if path.is_file() and path.name.casefold() == target_name:
            return path

    if not target_name.endswith(".pdf"):
        pdf_target_name = f"{target_name}.pdf"
        for path in base_folder.rglob("*.pdf"):
            if path.name.casefold() == pdf_target_name:
                return path

    topic_match = _find_by_topic(base_folder, discipline, topic)
    if topic_match is not None:
        return topic_match

    return None


def _find_by_topic(base_folder: Path, discipline: str, topic: str) -> Path | None:
    discipline_key = _normalize(discipline)
    topic_key = _normalize(topic)
    topic_number = _extract_aula_number(topic)

    candidates: list[tuple[int, Path]] = []
    for path in base_folder.rglob("*.pdf"):
        full_key = _normalize(str(path))
        score = 0

        if discipline_key and discipline_key in full_key:
            score += 5

        if topic_key and topic_key in full_key:
            score += 20

        if topic_number is not None and f"aula {topic_number:02d}" in full_key:
            score += 10

        if path.name.casefold() == "pdf.pdf":
            score += 1

        if score > 0:
            candidates.append((score, path))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _extract_aula_number(topic: str) -> int | None:
    match = re.search(r"\baula\s+(\d+)\b", topic, flags=re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1))


def _normalize(value: str) -> str:
    normalized = value.casefold()
    normalized = normalized.replace("_", " ")
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip()
