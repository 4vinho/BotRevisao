from __future__ import annotations

import sys
from pathlib import Path

from src.config import ConfigError, load_config
from src.pdf_toc_extractor import TOCExtractionError, extract_toc_entries
from src.summary_writer import write_summary_error_file, write_summary_file


def main() -> int:
    try:
        config = load_config(Path("config.yaml"))
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    pdf_paths = sorted(config.pdf_folder_path.rglob("*.pdf"))
    if not pdf_paths:
        print("No PDF files found.")
        return 1

    success_count = 0
    failure_count = 0

    for pdf_path in pdf_paths:
        try:
            entries = extract_toc_entries(pdf_path, max_scan_pages=config.toc_max_scan_pages)
            output_path = write_summary_file(config.logs_dir, pdf_path, entries)
            print(f"OK  | {pdf_path} -> {output_path}")
            success_count += 1
        except TOCExtractionError as exc:
            output_path = write_summary_error_file(config.logs_dir, pdf_path, str(exc))
            print(f"ERR | {pdf_path} -> {output_path} | {exc}")
            failure_count += 1

    print(f"\nFinished. Success={success_count} Failure={failure_count}")
    return 0 if success_count else 1


if __name__ == "__main__":
    raise SystemExit(main())
