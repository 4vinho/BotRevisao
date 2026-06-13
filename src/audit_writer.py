from __future__ import annotations

import re
from pathlib import Path

from src.content_selector import SelectedContent
from src.models import StudyItem
from src.pdf_toc_extractor import TOCEntry
from src.toc_matcher import TOCScoredCandidate


def write_prompt_audit(
    logs_dir: Path,
    study: StudyItem,
    pdf_name: str,
    prompt: str,
    selected_content: SelectedContent,
    estimated_tokens: int,
) -> Path:
    prompt_logs_dir = logs_dir / "prompts"
    prompt_logs_dir.mkdir(parents=True, exist_ok=True)

    filename = (
        f"{_slugify(study.disciplina)}__"
        f"{_slugify(study.assunto)[:80]}__"
        f"{_slugify(pdf_name)}.md"
    )
    output_path = prompt_logs_dir / filename

    output_path.write_text(
        _render_audit(
            study=study,
            pdf_name=pdf_name,
            prompt=prompt,
            selected_content=selected_content,
            estimated_tokens=estimated_tokens,
        ),
        encoding="utf-8",
    )
    return output_path


def write_toc_audit(
    logs_dir: Path,
    study: StudyItem,
    pdf_name: str,
    toc_entries: list[TOCEntry],
    ranked_candidates: list[TOCScoredCandidate],
    extraction_error: str | None = None,
) -> Path:
    toc_logs_dir = logs_dir / "toc"
    toc_logs_dir.mkdir(parents=True, exist_ok=True)

    filename = (
        f"{_slugify(study.disciplina)}__"
        f"{_slugify(study.assunto)[:80]}__"
        f"{_slugify(pdf_name)}.md"
    )
    output_path = toc_logs_dir / filename
    output_path.write_text(
        _render_toc_audit(
            study=study,
            pdf_name=pdf_name,
            toc_entries=toc_entries,
            ranked_candidates=ranked_candidates,
            extraction_error=extraction_error,
        ),
        encoding="utf-8",
    )
    return output_path


def _render_audit(
    study: StudyItem,
    pdf_name: str,
    prompt: str,
    selected_content: SelectedContent,
    estimated_tokens: int,
) -> str:
    return f"""# Auditoria do Prompt

## Metadados

- Disciplina: {study.disciplina}
- Assunto: {study.assunto}
- PDF: {pdf_name}
- Estrategia de selecao: {selected_content.source_strategy}
- Paginas: {selected_content.page_start} - {selected_content.page_end}
- Titulo do sumario: {selected_content.toc_title}
- Score do match: {selected_content.match_score}
- Caracteres enviados: {len(selected_content.text)}
- Estimativa de tokens: {estimated_tokens}

## Conteudo selecionado

```text
{selected_content.text}
```

## Prompt final enviado para a IA

```text
{prompt}
```
"""


def _render_toc_audit(
    study: StudyItem,
    pdf_name: str,
    toc_entries: list[TOCEntry],
    ranked_candidates: list[TOCScoredCandidate],
    extraction_error: str | None,
) -> str:
    toc_section = "\n".join(
        f"- {entry.title} (pagina {entry.page_start}, origem pagina {entry.source_page})"
        for entry in toc_entries
    ) or "- nenhum item detectado"

    candidate_section = "\n".join(
        f"- score={candidate.score:.2f} | {candidate.entry.title} | paginas {candidate.entry.page_start}-{candidate.page_end}"
        for candidate in ranked_candidates[:10]
    ) or "- nenhum candidato ranqueado"

    error_line = extraction_error or "nenhum"
    return f"""# Auditoria do Sumario

## Metadados

- Disciplina: {study.disciplina}
- Assunto: {study.assunto}
- PDF: {pdf_name}
- Erro de extracao/match: {error_line}

## Itens detectados no sumario

{toc_section}

## Ranking de candidatos

{candidate_section}
"""


def _slugify(value: str) -> str:
    lowered = value.casefold()
    lowered = re.sub(r"[^\w\s-]", "", lowered)
    lowered = re.sub(r"[\s-]+", "_", lowered)
    return lowered.strip("_") or "item"
