from __future__ import annotations

import csv
import re
from datetime import date, datetime
from io import StringIO
from urllib.parse import parse_qs, urlparse

import requests


REQUIRED_COLUMNS = {"Data", "Disciplina", "Assunto", "PDF"}
POSITIONAL_COLUMN_MAP = {
    0: "PDF",
    1: "Assunto",
    2: "Disciplina",
    3: "Data",
}
HEADER_ALIASES = {
    "aula": "Assunto",
    "assunto": "Assunto",
    "disciplina": "Disciplina",
    "data": "Data",
    "pdf": "PDF",
}


class SheetsAccessError(Exception):
    """Raised when the spreadsheet cannot be accessed."""


class MissingColumnsError(Exception):
    """Raised when required columns are absent."""


class NoStudiesFoundError(Exception):
    """Raised when there are no rows for the target date."""


def _sheet_url_to_csv_export(sheet_url: str) -> str:
    parsed = urlparse(sheet_url)
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", parsed.path)
    if not match:
        raise SheetsAccessError("Invalid Google Sheets URL.")

    spreadsheet_id = match.group(1)
    query = parse_qs(parsed.query)
    gid = query.get("gid", ["0"])[0]
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=csv&gid={gid}"


def read_sheet_rows(sheet_url: str) -> list[dict[str, str]]:
    csv_url = _sheet_url_to_csv_export(sheet_url)

    try:
        response = requests.get(csv_url, timeout=30)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise SheetsAccessError("Unable to download the spreadsheet as CSV.") from exc

    content = response.text.strip()
    if not content:
        raise SheetsAccessError("Spreadsheet returned empty content.")

    reader = csv.reader(StringIO(content))
    rows = list(reader)
    if not rows:
        raise SheetsAccessError("Spreadsheet returned no rows.")

    header_index, canonical_headers = _detect_headers(rows)
    data_start_index = header_index + 1

    parsed_rows: list[dict[str, str]] = []
    for raw_row in rows[data_start_index:]:
        row_values = list(raw_row) + [""] * max(0, len(canonical_headers) - len(raw_row))
        normalized_row = {
            canonical_headers[index]: row_values[index].strip()
            for index in range(min(len(canonical_headers), len(row_values)))
            if canonical_headers[index]
        }
        if any(normalized_row.values()):
            parsed_rows.append(normalized_row)
    return parsed_rows


def _build_canonical_headers(headers: list[str]) -> list[str]:
    canonical_headers: list[str] = []
    for index, header in enumerate(headers):
        normalized = header.strip()
        alias = HEADER_ALIASES.get(normalized.casefold())
        if alias:
            canonical_headers.append(alias)
            continue

        if normalized in REQUIRED_COLUMNS:
            canonical_headers.append(normalized)
            continue

        positional_name = POSITIONAL_COLUMN_MAP.get(index)
        if positional_name and not normalized:
            canonical_headers.append(positional_name)
            continue

        if positional_name and normalized.casefold() in {
            positional_name.casefold(),
            chr(ord("a") + index),
            f"coluna {chr(ord('a') + index)}",
        }:
            canonical_headers.append(positional_name)
            continue

        canonical_headers.append(normalized)

    return canonical_headers


def _detect_headers(rows: list[list[str]]) -> tuple[int, list[str]]:
    for index, row in enumerate(rows[:10]):
        normalized_headers = [cell.strip() for cell in row]
        canonical_headers = _build_canonical_headers(normalized_headers)
        missing = REQUIRED_COLUMNS - set(canonical_headers)
        if not missing:
            return index, canonical_headers

    for index, row in enumerate(rows[:10]):
        first_cell = (row[0] if row else "").strip()
        if len(row) >= 4 and _looks_like_date(first_cell):
            return index - 1, ["Data", "Disciplina", "Assunto", "PDF"]
        fourth_cell = (row[3] if len(row) > 3 else "").strip()
        if len(row) >= 4 and _looks_like_date(fourth_cell):
            return index - 1, ["PDF", "Assunto", "Disciplina", "Data"]

    raise MissingColumnsError(
        "Missing required columns: Assunto, Data, PDF. "
        "The sheet must contain headers or place the data in columns A/B/C/D."
    )


def _looks_like_date(value: str) -> bool:
    if not value:
        return False
    try:
        _parse_study_date(value)
        return True
    except ValueError:
        return False


def _parse_study_date(raw_date: str) -> date:
    value = raw_date.strip()
    formats = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported date format: {raw_date}")


def filter_rows_by_date(rows: list[dict[str, str]], target_date: date) -> list[dict[str, str]]:
    filtered: list[dict[str, str]] = []
    for row in rows:
        try:
            row_date = _parse_study_date(row.get("Data", ""))
        except ValueError:
            continue
        if row_date == target_date:
            filtered.append(row)

    if not filtered:
        raise NoStudiesFoundError(f"No study rows found for {target_date.isoformat()}.")
    return filtered
