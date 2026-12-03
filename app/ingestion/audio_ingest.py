from __future__ import annotations

import hashlib
from pathlib import Path


def discover_audio(root: str | Path) -> list[Path]:
    root_path = Path(root)
    if not root_path.exists():
        return []
    suffixes = {".wav", ".mp3", ".m4a", ".ogg"}
    return sorted(p for p in root_path.rglob("*") if p.is_file() and p.suffix.lower() in suffixes)


def ingest_audio(root: str | Path):
    chunks = []
    try:
        from faster_whisper import WhisperModel
    except Exception:  # pragma: no cover - optional dependency fallback
        return []

    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    for audio_path in discover_audio(root):
        segments, _ = model.transcribe(str(audio_path), beam_size=1)
        transcript = "\n".join(segment.text for segment in segments)
        audio_hash = hashlib.sha256(str(audio_path).encode("utf-8")).hexdigest()[:12]
        chunk = {
            "chunk_id": f"audio:{audio_hash}",
            "source_id": f"audio:{audio_path.stem}",
            "source_type": "audio",
            "modality": "audio",
            "content": transcript,
            "metadata": {
                "filename": audio_path.name,
                "source_path": str(audio_path),
                "timestamp_start": 0.0,
                "timestamp_end": 0.0,
                "transcription_model": "tiny",
                "equipment_model": None,
                "content_hash": hashlib.sha256(transcript.encode("utf-8")).hexdigest(),
                "ingestion_version": "v1",
            },
            "embedding": [],
        }
        chunks.append(chunk)
    return chunks
