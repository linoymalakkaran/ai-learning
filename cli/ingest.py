"""CLI entrypoint: python -m cli.ingest <pdf-path>."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.config import get_settings
from app.ingest.pipeline import IngestionPipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m cli.ingest",
        description="Ingest the algebra textbook PDF into the local retrieval index.",
    )
    parser.add_argument(
        "pdf_path",
        nargs="?",
        type=Path,
        help="Path to the PDF. Defaults to <DATA_DIR>/<PDF_FILENAME>.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    pdf_path = args.pdf_path or (settings.data_dir / settings.pdf_filename)

    if not pdf_path.exists():
        print(f"error: pdf not found: {pdf_path}", file=sys.stderr)
        return 2

    pipeline = IngestionPipeline(settings=settings)
    report = pipeline.run(pdf_path)

    print(
        f"ingest ok: pages={report.pages} sections={report.sections_detected} "
        f"chunks={report.chunks_written} index={settings.chunks_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
