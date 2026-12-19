import json
from collections import Counter
from pathlib import Path
import pika

from messaging import DLQ_QUEUE, get_connection, setup_topology
from state_store import DATA_DIR

OUTBOX_PATH = DATA_DIR / "outbox_emails.log"
TIMETABLE_PATH = DATA_DIR / "timetable.json"


def summarize_outbox() -> None:
    if not OUTBOX_PATH.exists():
        print("Outbox not found.")
        return
    lines = OUTBOX_PATH.read_text(encoding="utf-8").splitlines()
    workers = Counter()
    exams = Counter()
    for line in lines:
        parts = dict(p.split("=", 1) for p in line.split() if "=" in p)
        workers[parts.get("worker", "unknown")] += 1
        exams[parts.get("exam_id", "unknown")] += 1
    print("Emails per worker:", dict(workers))
    print("Unique exams emailed:", len(exams), "| Total email lines:", len(lines))


def summarize_timetable() -> None:
    if not TIMETABLE_PATH.exists():
        print("Timetable not found.")
        return
    tt = json.loads(TIMETABLE_PATH.read_text(encoding="utf-8"))
    ids = []
    for day, items in tt.get("days", {}).items():
        for item in items:
            ids.append(item["exam_id"])
    counts = Counter(ids)
    duplicates = {k: v for k, v in counts.items() if v > 1}
    print("Timetable total exams:", len(ids), "| Duplicates:", duplicates)


def inspect_dlq(limit: int = 20) -> None:
    conn = get_connection()
    ch = conn.channel()
    setup_topology(ch)
    items = []
    for _ in range(limit):
        method, props, body = ch.basic_get(queue=DLQ_QUEUE, auto_ack=False)
        if method is None:
            break
        headers = (props.headers if props and props.headers else {}) or {}
        items.append(
            {
                "message_id": props.message_id if props else None,
                "headers": headers,
                "body": body.decode("utf-8", errors="replace"),
            }
        )
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
    conn.close()
    print(f"DLQ sample count: {len(items)}")
    print(json.dumps(items, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    summarize_outbox()
    summarize_timetable()
    inspect_dlq()