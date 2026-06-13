from __future__ import annotations

import sys
from pathlib import Path

from src.config import AppConfig, ConfigError, load_config
from src.date_utils import get_yesterday, parse_target_date
from src.logger import setup_logger
from src.review_service import ReviewService


def process_review(config: AppConfig) -> int:
    logger = setup_logger(config.logs_dir)
    logger.info("Starting review bot execution.")
    if config.target_date:
        target_date = parse_target_date(config.target_date)
        logger.info("Using configured target date: %s", target_date.isoformat())
    else:
        target_date = get_yesterday(config.timezone)
    return ReviewService(config, logger).run_for_date(target_date)


def apply_cli_overrides(config: AppConfig, argv: list[str]) -> AppConfig:
    if len(argv) > 1:
        cli_target_date = argv[1].strip()
        parse_target_date(cli_target_date)
        config.target_date = cli_target_date
    return config


def main() -> int:
    try:
        config = load_config(Path("config.yaml"))
        config = apply_cli_overrides(config, sys.argv)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Invalid target date: {exc}", file=sys.stderr)
        return 1

    return process_review(config)


if __name__ == "__main__":
    raise SystemExit(main())
