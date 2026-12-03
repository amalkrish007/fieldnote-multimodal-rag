from __future__ import annotations

import argparse
import json

from app.services.document_service import DocumentService


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest PDF/TXT documents into Fieldnote")
    parser.add_argument(
        "--source-root",
        default=None,
        help="Directory containing PDF/TXT files (defaults to uploads + data/raw/manuals)",
    )
    args = parser.parse_args()
    service = DocumentService()
    result = service.ingest_from_request(source_root=args.source_root)
    print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
