import os
from pathlib import Path

DEFAULT_OUTBOX_PATH = Path(
    os.getenv("OUTBOX_PATH", "/tmp/exam_data/outbox_emails.log")
)


def summarize_outbox(path: Path = DEFAULT_OUTBOX_PATH) -> dict[str, int]:
    if not path.exists():
        return {"total_lines": 0}
    lines = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return {"total_lines": len(lines)}