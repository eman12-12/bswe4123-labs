import json
import logging
import pika

from messaging import (
    TIMETABLE_QUEUE,
    get_connection,
    send_to_dlq,
    setup_topology,
)
from state_store import DATA_DIR, IdempotencyStore, atomic_write_json

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | timetable | %(message)s",
)
logger = logging.getLogger("timetable")

TIMETABLE_PATH = DATA_DIR / "timetable.json"
store = IdempotencyStore("timetable")


def load_timetable() -> dict:
    if TIMETABLE_PATH.exists():
        return json.loads(TIMETABLE_PATH.read_text(encoding="utf-8"))
    return {"days": {}}


def on_message(ch, method, properties, body: bytes) -> None:
    msg_id = (
        properties.message_id
        if properties and properties.message_id
        else "missing-id"
    )
    headers = (properties.headers if properties and properties.headers else {}) or {}
    retries = int(headers.get("x-retries", 0))

    try:
        envelope = json.loads(body.decode("utf-8"))
        data = envelope["data"]
        exam_id = data["exam_id"]
        day = data["date"]
        course = data["course"]
        room = data["room"]
    except Exception as exc:
        logger.error("MALFORMED message_id=%s err=%s -> DLQ", msg_id, exc)
        send_to_dlq(ch, body, msg_id, "malformed_payload", TIMETABLE_QUEUE, retries)
        ch.basic_ack(delivery_tag=method.delivery_tag)
        return

    if store.has_seen(msg_id):
        logger.info("SKIP_DUPLICATE message_id=%s exam_id=%s", msg_id, exam_id)
        ch.basic_ack(delivery_tag=method.delivery_tag)
        return

    tt = load_timetable()
    day_list = tt["days"].setdefault(day, [])
    if not any(item["exam_id"] == exam_id for item in day_list):
        day_list.append({"exam_id": exam_id, "course": course, "room": room})
        atomic_write_json(TIMETABLE_PATH, tt)

    store.mark_seen(msg_id)
    logger.info("UPDATED timetable message_id=%s exam_id=%s day=%s", msg_id, exam_id, day)
    ch.basic_ack(delivery_tag=method.delivery_tag)


def main() -> None:
    conn = get_connection()
    ch = conn.channel()
    setup_topology(ch)
    ch.basic_qos(prefetch_count=1)
    ch.basic_consume(queue=TIMETABLE_QUEUE, on_message_callback=on_message)
    logger.info("Timetable consumer started on %s", TIMETABLE_QUEUE)
    try:
        ch.start_consuming()
    except KeyboardInterrupt:
        ch.stop_consuming()
    finally:
        conn.close()


if __name__ == "__main__":
    main()