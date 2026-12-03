from __future__ import annotations

import hashlib
from pathlib import Path


def discover_txts(root: str | Path) -> list[Path]:
    root_path = Path(root)
    if not root_path.exists():
        return []
    suffixes = {".txt", ".md"}
    return sorted(p for p in root_path.rglob("*") if p.is_file() and p.suffix.lower() in suffixes)


def read_text_file(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def load_txt_document(path: str | Path) -> dict:
    file_path = Path(path)
    text = read_text_file(file_path)
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    document_id = f"doc:{hashlib.sha256(str(file_path.resolve()).encode('utf-8')).hexdigest()[:16]}"
    return {
        "document_id": document_id,
        "filename": file_path.name,
        "source_type": "document",
        "path": str(file_path.resolve()),
        "page_count": 1,
        "content_hash": content_hash,
        "pages": [{"page_number": 1, "text": text}],
    }
