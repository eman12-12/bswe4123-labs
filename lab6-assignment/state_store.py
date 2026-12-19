import json
import os
import tempfile
from pathlib import Path

DATA_DIR = Path(os.getenv("LAB6_DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)


def atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


class IdempotencyStore:
    def __init__(self, name: str):
        self.path = DATA_DIR / f"seen_{name}.json"
        self._seen: set[str] = set()
        if self.path.exists():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self._seen = set(raw.get("message_ids", []))

    def has_seen(self, message_id: str) -> bool:
        return message_id in self._seen

    def mark_seen(self, message_id: str) -> None:
        self._seen.add(message_id)
        atomic_write_json(self.path, {"message_ids": sorted(self._seen)})