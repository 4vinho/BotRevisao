from __future__ import annotations

import re
from pathlib import Path

from src.pdf_toc_extractor import TOCEntry


def write_summary_file(base_dir: Path, pdf_path: Path, entries: list[TOCEntry]) -> Path:
    summaries_dir = base_dir / "summaries"
    summaries_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{_slugify(pdf_path.parent.name)}__{_slugify(pdf_path.name)}.md"
    output_path = summaries_dir / filename
    output_path.write_text(_render_summary(pdf_path, entries), encoding="utf-8")
    return output_path


def write_summary_error_file(base_dir: Path, pdf_path: Path, error_message: str) -> Path:
    summaries_dir = base_dir / "summaries"
    summaries_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{_slugify(pdf_path.parent.name)}__{_slugify(pdf_path.name)}.md"
    output_path = summaries_dir / filename
    output_path.write_text(
        f"# Sumario extraido\n\n- PDF: {pdf_path}\n- Status: falha\n- Erro: {error_message}\n",
        encoding="utf-8",
    )
    return output_path


def _render_summary(pdf_path: Path, entries: list[TOCEntry]) -> str:
    lines = [
        "# Sumario extraido",
        "",
        f"- PDF: {pdf_path}",
        f"- Itens detectados: {len(entries)}",
        "",
        "## Itens",
        "",
    ]
    for entry in entries:
        lines.append(f"- {entry.title} -> pagina {entry.page_start} (detectado na pagina {entry.source_page})")
    lines.append("")
    return "\n".join(lines)


def _slugify(value: str) -> str:
    lowered = value.casefold()
    lowered = re.sub(r"[^\w\s-]", "", lowered)
    lowered = re.sub(r"[\s-]+", "_", lowered)
    return lowered.strip("_") or "item"
