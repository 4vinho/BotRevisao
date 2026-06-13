from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class StudyItem:
    disciplina: str
    assunto: str
    pdf: str


@dataclass(slots=True)
class GeneratedQuestion:
    question: str
    answer: str
    explanation: str


@dataclass(slots=True)
class ReviewItem:
    disciplina: str
    assunto: str
    pdf: str
    questions: list[GeneratedQuestion]
