import json
import logging
import signal
from messaging import NOTIFIER_QUEUE, get_connection, setup_topology
from state_store import IdempotencyStore

store = IdempotencyStore("timetable")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | timetable | %(message)s",
    )
    logger = logging.getLogger("timetable")

    conn = get_connection()
    ch = conn.channel()
    setup_topology(ch)
    ch.basic_qos(prefetch_count=1)

    def handle_stop(signum, frame) -> None:
        logger.info("Stopping timetable (signal=%s)", signum)
        if conn.is_open:
            conn.add_callback_threadsafe(lambda: ch.stop_consuming())

    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)

    def on_message(ch, method, properties, body: bytes) -> None:
        msg_id = properties.message_id if properties and properties.message_id else "missing-id"
        try:
            data = json.loads(body.decode("utf-8"))["data"]
            exam_id = data["exam_id"]
        except Exception as exc:
            logger.error("Invalid payload msg_id=%s err=%s", msg_id, exc)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        if store.has_seen(msg_id):
            logger.info("Duplicate skipped msg_id=%s exam_id=%s", msg_id, exam_id)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        store.mark_seen(msg_id)
        logger.info("Timetable recorded exam_id=%s course=%s date=%s", exam_id, data["course"], data["date"])
        ch.basic_ack(delivery_tag=method.delivery_tag)

    ch.basic_consume(queue=NOTIFIER_QUEUE, on_message_callback=on_message)
    logger.info("Timetable consumer started")
    try:
        ch.start_consuming()
    finally:
        if conn.is_open:
            conn.close()


if __name__ == "__main__":
    main()