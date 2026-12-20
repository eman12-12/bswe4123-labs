from pathlib import Path
import threading

DATA_DIR = Path("/tmp/exam_data")


class IdempotencyStore:
    def __init__(self, name: str) -> None:
        self._path = DATA_DIR / f"{name}_seen.txt"
        self._lock = threading.Lock()
        self._seen: set[str] = set()
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            with self._path.open("r", encoding="utf-8") as f:
                self._seen = {line.strip() for line in f if line.strip()}

    def has_seen(self, message_id: str) -> bool:
        with self._lock:
            return message_id in self._seen

    def mark_seen(self, message_id: str) -> None:
        with self._lock:
            if message_id in self._seen:
                return
            self._seen.add(message_id)
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as f:
                f.write(message_id + "\n")