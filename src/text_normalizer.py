from __future__ import annotations

import re
import unicodedata


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    lowered = without_accents.casefold().replace("_", " ")
    return re.sub(r"\s+", " ", lowered).strip()


def tokenize_keywords(value: str) -> list[str]:
    normalized = normalize_text(value)
    return [token for token in re.findall(r"\w+", normalized) if len(token) > 2]
