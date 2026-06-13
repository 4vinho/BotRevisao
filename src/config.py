from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

from src.date_utils import parse_target_date


class ConfigError(Exception):
    """Raised when the application configuration is invalid."""


@dataclass(slots=True)
class AppConfig:
    google_sheet_url: str
    pdf_folder_path: Path
    obsidian_output_path: Path
    timezone: str
    target_date: str | None
    questions_per_subject: int
    content_selection_mode: str
    toc_max_scan_pages: int
    toc_max_section_pages: int
    toc_min_match_score: float
    max_source_chars: int
    llm_backend: str
    codex_command: str
    codex_model: str
    openai_api_key: str | None
    openai_model: str | None
    logs_dir: Path


def _require_string(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"Missing or invalid '{key}' in config.yaml.")
    return value.strip()


def load_config(config_path: Path) -> AppConfig:
    load_dotenv()

    if not config_path.exists():
        raise ConfigError(f"Configuration file not found: {config_path}")

    try:
        raw_data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {config_path}: {exc}") from exc

    if not isinstance(raw_data, dict):
        raise ConfigError("config.yaml must contain a mapping of configuration keys.")

    google_sheet_url = _require_string(raw_data, "GOOGLE_SHEET_URL")
    pdf_folder_path = Path(_require_string(raw_data, "PDF_FOLDER_PATH")).expanduser()
    obsidian_output_path = Path(_require_string(raw_data, "OBSIDIAN_OUTPUT_PATH")).expanduser()
    timezone = _require_string(raw_data, "TIMEZONE")

    target_date = str(raw_data.get("TARGET_DATE", "")).strip() or None
    if target_date is not None:
        try:
            parse_target_date(target_date)
        except ValueError as exc:
            raise ConfigError(str(exc)) from exc

    questions_per_subject = raw_data.get("QUESTIONS_PER_SUBJECT", 5)
    if not isinstance(questions_per_subject, int) or questions_per_subject <= 0:
        raise ConfigError("QUESTIONS_PER_SUBJECT must be a positive integer.")

    content_selection_mode = str(raw_data.get("CONTENT_SELECTION_MODE", "toc_only")).strip().lower()
    if content_selection_mode not in {"toc_only", "toc_required", "snippet_fallback"}:
        raise ConfigError(
            "CONTENT_SELECTION_MODE must be one of 'toc_only', 'toc_required' or 'snippet_fallback'."
        )

    toc_max_scan_pages = raw_data.get("TOC_MAX_SCAN_PAGES", 12)
    toc_max_section_pages = raw_data.get("TOC_MAX_SECTION_PAGES", 10)
    max_source_chars = raw_data.get("MAX_SOURCE_CHARS", 6000)
    toc_min_match_score = raw_data.get("TOC_MIN_MATCH_SCORE", 0.55)

    if not isinstance(toc_max_scan_pages, int) or toc_max_scan_pages <= 0:
        raise ConfigError("TOC_MAX_SCAN_PAGES must be a positive integer.")
    if not isinstance(toc_max_section_pages, int) or toc_max_section_pages <= 0:
        raise ConfigError("TOC_MAX_SECTION_PAGES must be a positive integer.")
    if not isinstance(max_source_chars, int) or max_source_chars <= 0:
        raise ConfigError("MAX_SOURCE_CHARS must be a positive integer.")
    if not isinstance(toc_min_match_score, (float, int)) or float(toc_min_match_score) <= 0:
        raise ConfigError("TOC_MIN_MATCH_SCORE must be a positive number.")

    llm_backend = str(raw_data.get("LLM_BACKEND", "codex_cli")).strip().lower()
    if llm_backend not in {"codex_cli", "openai_api"}:
        raise ConfigError("LLM_BACKEND must be either 'codex_cli' or 'openai_api'.")

    codex_command = str(raw_data.get("CODEX_COMMAND", "codex")).strip()
    codex_model = str(raw_data.get("CODEX_MODEL", "")).strip()

    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip() or None
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip() or None
    if llm_backend == "openai_api" and not openai_api_key:
        raise ConfigError("OPENAI_API_KEY is required when LLM_BACKEND is 'openai_api'.")

    logs_dir = Path(raw_data.get("LOGS_DIR", "logs")).expanduser()

    return AppConfig(
        google_sheet_url=google_sheet_url,
        pdf_folder_path=pdf_folder_path,
        obsidian_output_path=obsidian_output_path,
        timezone=timezone,
        target_date=target_date,
        questions_per_subject=questions_per_subject,
        content_selection_mode=content_selection_mode,
        toc_max_scan_pages=toc_max_scan_pages,
        toc_max_section_pages=toc_max_section_pages,
        toc_min_match_score=float(toc_min_match_score),
        max_source_chars=max_source_chars,
        llm_backend=llm_backend,
        codex_command=codex_command,
        codex_model=codex_model,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
        logs_dir=logs_dir,
    )
