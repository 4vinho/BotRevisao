from __future__ import annotations

import logging
from datetime import date

from src.config import AppConfig
from src.audit_writer import write_prompt_audit, write_toc_audit
from src.content_selector import ContentSelectionError, select_content
from src.models import GeneratedQuestion, ReviewItem, StudyItem
from src.obsidian_writer import write_answers_file, write_questions_file
from src.pdf_finder import find_pdf
from src.pdf_toc_extractor import TOCExtractionError, extract_toc_entries
from src.question_generator import QuestionGenerationError, QuestionGenerator
from src.sheets_reader import (
    MissingColumnsError,
    NoStudiesFoundError,
    SheetsAccessError,
    filter_rows_by_date,
    read_sheet_rows,
)
from src.token_estimator import estimate_tokens
from src.toc_matcher import rank_toc_entries
from src.summary_writer import write_summary_error_file, write_summary_file


class ReviewService:
    def __init__(self, config: AppConfig, logger: logging.Logger) -> None:
        self._config = config
        self._logger = logger
        self._generator = QuestionGenerator(
            backend=config.llm_backend,
            questions_per_subject=config.questions_per_subject,
            logger=logger,
            codex_command=config.codex_command,
            codex_model=config.codex_model,
            openai_api_key=config.openai_api_key,
            openai_model=config.openai_model,
        )

    def run_for_date(self, target_date: date) -> int:
        self._logger.info("Target review date: %s", target_date.isoformat())

        try:
            studies = self._load_studies(target_date)
        except SheetsAccessError as exc:
            self._logger.exception("Failed to access Google Sheets: %s", exc)
            return 1
        except MissingColumnsError as exc:
            self._logger.exception("Required columns are missing: %s", exc)
            return 1
        except NoStudiesFoundError as exc:
            self._logger.warning("%s", exc)
            return 0

        review_items = self._build_review_items(studies)
        if not review_items:
            self._logger.warning("No review content was generated for %s.", target_date.isoformat())
            return 0

        try:
            questions_path = write_questions_file(
                self._config.obsidian_output_path,
                target_date,
                review_items,
            )
            answers_path = write_answers_file(
                self._config.obsidian_output_path,
                target_date,
                review_items,
            )
        except OSError as exc:
            self._logger.exception("Failed to save markdown files to Obsidian: %s", exc)
            return 1

        self._logger.info("Questions file written to %s", questions_path)
        self._logger.info("Answers file written to %s", answers_path)
        self._logger.info("Review bot execution finished successfully.")
        return 0

    def _load_studies(self, target_date: date) -> list[StudyItem]:
        rows = read_sheet_rows(self._config.google_sheet_url)
        filtered_rows = filter_rows_by_date(rows, target_date)
        return [
            StudyItem(
                disciplina=row["Disciplina"].strip(),
                assunto=row["Assunto"].strip(),
                pdf=row["PDF"].strip(),
            )
            for row in filtered_rows
        ]

    def _build_review_items(self, studies: list[StudyItem]) -> list[ReviewItem]:
        review_items: list[ReviewItem] = []
        for study in studies:
            review_item = self._process_study(study)
            if review_item is not None:
                review_items.append(review_item)
        return review_items

    def _process_study(self, study: StudyItem) -> ReviewItem | None:
        self._logger.info(
            "Processing discipline='%s' topic='%s' pdf='%s'",
            study.disciplina,
            study.assunto,
            study.pdf,
        )

        pdf_path = find_pdf(
            self._config.pdf_folder_path,
            study.pdf,
            study.disciplina,
            study.assunto,
        )
        if pdf_path is None:
            self._logger.error("PDF not found for topic '%s': %s", study.assunto, study.pdf)
            return None

        if self._config.content_selection_mode == "toc_required":
            self._write_toc_audit(study, pdf_path.name, pdf_path)

        try:
            selected_content = select_content(
                pdf_path=pdf_path,
                discipline=study.disciplina,
                topic=study.assunto,
                config=self._config,
            )
        except ContentSelectionError as exc:
            self._logger.exception("Failed to select content from PDF '%s': %s", pdf_path, exc)
            return None

        estimated_tokens = estimate_tokens(selected_content.text)
        self._logger.info(
            "Selected content via '%s' for topic '%s' | pages=%s-%s | chars=%s | est_tokens=%s | toc_title='%s' | match_score=%s",
            selected_content.source_strategy,
            study.assunto,
            selected_content.page_start,
            selected_content.page_end,
            len(selected_content.text),
            estimated_tokens,
            selected_content.toc_title,
            f"{selected_content.match_score:.2f}" if selected_content.match_score is not None else None,
        )

        prompt = self._generator.build_prompt(
            discipline=study.disciplina,
            topic=study.assunto,
            source_name=pdf_path.name,
            source_content=selected_content.text,
        )
        audit_path = write_prompt_audit(
            logs_dir=self._config.logs_dir,
            study=study,
            pdf_name=pdf_path.name,
            prompt=prompt,
            selected_content=selected_content,
            estimated_tokens=estimated_tokens,
        )
        self._logger.info("Prompt audit written to %s", audit_path)

        try:
            generated = self._generator.generate(
                discipline=study.disciplina,
                topic=study.assunto,
                source_name=pdf_path.name,
                source_content=selected_content.text,
            )
        except QuestionGenerationError as exc:
            self._logger.exception("Failed to generate questions for '%s': %s", study.assunto, exc)
            return None

        return ReviewItem(
            disciplina=study.disciplina,
            assunto=study.assunto,
            pdf=pdf_path.name,
            questions=[GeneratedQuestion(**item) for item in generated],
        )

    def _write_toc_audit(self, study: StudyItem, pdf_name: str, pdf_path) -> None:
        try:
            toc_entries = extract_toc_entries(
                pdf_path,
                max_scan_pages=self._config.toc_max_scan_pages,
            )
            summary_path = write_summary_file(self._config.logs_dir, pdf_path, toc_entries)
            ranked_candidates = rank_toc_entries(
                entries=toc_entries,
                discipline=study.disciplina,
                topic=study.assunto,
                max_section_pages=self._config.toc_max_section_pages,
            )
            error_message = None
        except TOCExtractionError as exc:
            toc_entries = []
            ranked_candidates = []
            error_message = str(exc)
            summary_path = write_summary_error_file(self._config.logs_dir, pdf_path, error_message)

        audit_path = write_toc_audit(
            logs_dir=self._config.logs_dir,
            study=study,
            pdf_name=pdf_name,
            toc_entries=toc_entries,
            ranked_candidates=ranked_candidates,
            extraction_error=error_message,
        )
        self._logger.info("Summary extraction written to %s", summary_path)
        self._logger.info("TOC audit written to %s", audit_path)
