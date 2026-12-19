import argparse
import json
import logging
import random
import time
import pika

from messaging import (
    NOTIFIER_QUEUE,
    ROUTING_KEY,
    get_connection,
    publish_event,
    send_to_dlq,
    setup_topology,
)
from state_store import DATA_DIR, IdempotencyStore

MAX_RETRIES = 3
OUTBOX_PATH = DATA_DIR / "outbox_emails.log"
store = IdempotencyStore("notifier")


def append_outbox(line: str) -> None:
    OUTBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTBOX_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", default="w1")
    parser.add_argument("--fail-rate", type=float, default=0.0)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s | %(levelname)s | notifier-{args.worker_id} | %(message)s",
    )
    logger = logging.getLogger(f"notifier-{args.worker_id}")
    rng = random.Random()

    conn = get_connection()
    ch = conn.channel()
    setup_topology(ch)
    ch.basic_qos(prefetch_count=1)

    sent_count = 0
    retry_count = 0

    def on_message(ch, method, properties, body: bytes) -> None:
        nonlocal sent_count, retry_count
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
            students = data["students"]
            course = data["course"]
            date_str = data["date"]
        except Exception as exc:
            logger.error("MALFORMED message_id=%s err=%s -> DLQ", msg_id, exc)
            send_to_dlq(ch, body, msg_id, "malformed_payload", NOTIFIER_QUEUE, retries)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        if store.has_seen(msg_id):
            logger.info("SKIP_DUPLICATE message_id=%s exam_id=%s", msg_id, exam_id)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        if rng.random() < args.fail_rate:
            next_retry = retries + 1
            retry_count += 1
            if next_retry > MAX_RETRIES:
                logger.error(
                    "MAX_RETRIES_EXCEEDED message_id=%s exam_id=%s -> DLQ",
                    msg_id,
                    exam_id,
                )
                send_to_dlq(ch, body, msg_id, "max_retries_exceeded", NOTIFIER_QUEUE, retries)
                ch.basic_ack(delivery_tag=method.delivery_tag)
                return

            backoff_sec = 0.5 * (2 ** (next_retry - 1))
            logger.warning(
                "RETRY message_id=%s exam_id=%s attempt=%d/%d backoff=%.1fs",
                msg_id,
                exam_id,
                next_retry,
                MAX_RETRIES,
                backoff_sec,
            )
            time.sleep(backoff_sec)
            publish_event(
                routing_key=ROUTING_KEY,
                payload=data,
                message_id=msg_id,
                retries=next_retry,
            )
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        for s in students:
            append_outbox(
                f"worker={args.worker_id} msg_id={msg_id} exam_id={exam_id} "
                f"to={s} course={course} date={date_str}"
            )
            sent_count += 1

        store.mark_seen(msg_id)
        logger.info(
            "SENT message_id=%s exam_id=%s total_sent_by_worker=%d retries_seen=%d",
            msg_id,
            exam_id,
            sent_count,
            retry_count,
        )
        ch.basic_ack(delivery_tag=method.delivery_tag)

    ch.basic_consume(queue=NOTIFIER_QUEUE, on_message_callback=on_message)
    logger.info("Notifier %s started (fail_rate=%.2f)", args.worker_id, args.fail_rate)
    try:
        ch.start_consuming()
    except KeyboardInterrupt:
        ch.stop_consuming()
    finally:
        conn.close()


if __name__ == "__main__":
    main()