from __future__ import annotations

from datetime import date
from pathlib import Path

from src.models import ReviewItem


def write_questions_file(output_dir: Path, target_date: date, review_items: list[ReviewItem]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{target_date.isoformat()} - Perguntas.md"
    output_path.write_text(_render_questions(target_date, review_items), encoding="utf-8")
    return output_path


def write_answers_file(output_dir: Path, target_date: date, review_items: list[ReviewItem]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{target_date.isoformat()} - Perguntas e Respostas.md"
    output_path.write_text(_render_answers(target_date, review_items), encoding="utf-8")
    return output_path


def _render_questions(target_date: date, review_items: list[ReviewItem]) -> str:
    lines = [f"# Revisao {target_date.isoformat()}", ""]
    for item in review_items:
        lines.append(f"## {item.disciplina} - {item.assunto}")
        lines.append("")
        for index, question in enumerate(item.questions, start=1):
            lines.append(f"{index}. {question.question}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _render_answers(target_date: date, review_items: list[ReviewItem]) -> str:
    lines = [f"# Revisao {target_date.isoformat()} - Perguntas e Respostas", ""]
    for item in review_items:
        lines.append(f"## {item.disciplina} - {item.assunto}")
        lines.append(f"_PDF: {item.pdf}_")
        lines.append("")
        for index, question in enumerate(item.questions, start=1):
            lines.append(f"### {index}. {question.question}")
            lines.append("")
            lines.append(f"**Gabarito:** {question.answer}")
            lines.append("")
            lines.append(f"**Comentario:** {question.explanation}")
            lines.append("")
    return "\n".join(lines).strip() + "\n"
