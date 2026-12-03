from __future__ import annotations

import json
from pathlib import Path


def load_questions(path: Path) -> list[dict]:
    items: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
    return items


def summarize(path: Path) -> dict[str, int]:
    questions = load_questions(path)
    counts = {
        "total": len(questions),
        "visual": sum(1 for q in questions if q.get("category") == "visual"),
        "answerable": sum(1 for q in questions if q.get("answerable") is True),
        "insufficient": sum(1 for q in questions if q.get("category") == "insufficient"),
    }
    return counts


if __name__ == "__main__":
    path = Path(__file__).resolve().with_name("questions.jsonl")
    print(json.dumps(summarize(path), indent=2))
