from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from src.pdf_extractor import PDFExtractionError


def open_pdf(pdf_path: Path) -> PdfReader:
    try:
        return PdfReader(str(pdf_path))
    except Exception as exc:  # pragma: no cover - library exceptions vary
        raise PDFExtractionError(f"Unable to open PDF: {pdf_path}") from exc


def extract_page_text(reader: PdfReader, page_number: int) -> str:
    try:
        return reader.pages[page_number - 1].extract_text() or ""
    except Exception as exc:  # pragma: no cover - library exceptions vary
        raise PDFExtractionError(f"Unable to extract text from page {page_number}.") from exc
