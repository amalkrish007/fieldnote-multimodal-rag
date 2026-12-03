from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf

from app.ingestion.txt_ingest import load_txt_document


def load_pdf_document(path: str | Path) -> dict:
    file_path = Path(path)
    doc = pymupdf.open(file_path)
    pages = []
    full_text_parts: list[str] = []
    try:
        for page_number in range(doc.page_count):
            page = doc.load_page(page_number)
            text = page.get_text("text").strip()
            pages.append({"page_number": page_number + 1, "text": text})
            if text:
                full_text_parts.append(text)
    finally:
        doc.close()

    joined = "\n\n".join(full_text_parts)
    content_hash = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    document_id = f"doc:{hashlib.sha256(str(file_path.resolve()).encode('utf-8')).hexdigest()[:16]}"
    return {
        "document_id": document_id,
        "filename": file_path.name,
        "source_type": "manual",
        "path": str(file_path.resolve()),
        "page_count": len(pages),
        "content_hash": content_hash,
        "pages": pages,
    }


def load_document(path: str | Path) -> dict:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return load_pdf_document(file_path)
    if suffix in {".txt", ".md"}:
        return load_txt_document(file_path)
    raise ValueError(f"Unsupported document type: {suffix}")


def discover_documents(root: str | Path) -> list[Path]:
    root_path = Path(root)
    if not root_path.exists():
        return []
    suffixes = {".pdf", ".txt", ".md"}
    return sorted(p for p in root_path.rglob("*") if p.is_file() and p.suffix.lower() in suffixes)
