from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf


def discover_pdfs(root: str | Path) -> list[Path]:
    root_path = Path(root)
    if not root_path.exists():
        return []
    return sorted(p for p in root_path.rglob("*.pdf") if p.is_file())


def ingest_pdfs(root: str | Path, output_dir: str | Path | None = None):
    """Legacy page-level PDF ingest used by multimodal /ingest."""
    output_root = Path(output_dir) if output_dir else Path(root).parent / "processed" / "pdf_pages"
    output_root.mkdir(parents=True, exist_ok=True)
    chunks = []
    for pdf_path in discover_pdfs(root):
        doc = pymupdf.open(pdf_path)
        try:
            for page_number in range(doc.page_count):
                page = doc.load_page(page_number)
                text = page.get_text("text")
                page_hash = hashlib.sha256(f"{pdf_path}:{page_number}".encode("utf-8")).hexdigest()[:12]
                image_path = output_root / f"{page_hash}.png"
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
                pixmap.save(str(image_path))
                chunk = {
                    "chunk_id": f"manual:{page_hash}",
                    "source_id": f"manual:{pdf_path.stem}",
                    "source_type": "manual",
                    "modality": "text",
                    "content": text.strip() or f"Manual page {page_number + 1} from {pdf_path.name}.",
                    "metadata": {
                        "document_id": pdf_path.stem,
                        "filename": pdf_path.name,
                        "page_number": page_number + 1,
                        "source_path": str(pdf_path),
                        "image_path": str(image_path),
                        "equipment_model": None,
                        "content_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                        "ingestion_version": "v1",
                    },
                    "embedding": [],
                }
                chunks.append(chunk)
        finally:
            doc.close()
    return chunks
