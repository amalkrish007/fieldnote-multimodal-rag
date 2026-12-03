from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, UnidentifiedImageError


def discover_images(root: str | Path) -> list[Path]:
    root_path = Path(root)
    if not root_path.exists():
        return []
    suffixes = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    return sorted(p for p in root_path.rglob("*") if p.is_file() and p.suffix.lower() in suffixes)


def ingest_images(root: str | Path):
    chunks = []
    for image_path in discover_images(root):
        try:
            with Image.open(image_path) as img:
                width, height = img.size
                img.verify()
        except (UnidentifiedImageError, OSError):
            continue

        image_hash = hashlib.sha256(str(image_path).encode("utf-8")).hexdigest()[:12]
        chunk = {
            "chunk_id": f"photo:{image_hash}",
            "source_id": f"photo:{image_path.stem}",
            "source_type": "photo",
            "modality": "image",
            "content": f"Field photo: {image_path.name}",
            "metadata": {
                "filename": image_path.name,
                "source_path": str(image_path),
                "image_path": str(image_path),
                "width": width,
                "height": height,
                "equipment_model": None,
                "content_hash": image_hash,
                "ingestion_version": "v1",
            },
            "embedding": [],
        }
        chunks.append(chunk)
    return chunks
