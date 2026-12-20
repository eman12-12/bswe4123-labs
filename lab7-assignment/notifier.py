import argparse
import json
import logging
import os
import random
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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

HEALTH_PORT = int(os.getenv("HEALTH_PORT", "8000"))
health_state = {"alive": True, "broker_ready": False}
health_lock = threading.Lock()


def set_broker_ready(ready: bool) -> None:
    with health_lock:
        health_state["broker_ready"] = ready


def set_alive(alive: bool) -> None:
    with health_lock:
        health_state["alive"] = alive


def is_broker_reachable() -> bool:
    host = os.getenv("RABBITMQ_HOST", "rabbitmq")
    port = int(os.getenv("RABBITMQ_PORT", "5672"))
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        with health_lock:
            alive = health_state["alive"]
            broker_ready = health_state["broker_ready"]

        ready = alive and broker_ready and is_broker_reachable()

        if self.path == "/health/live":
            status = 200 if alive else 503
            payload = {"status": "alive" if alive else "unhealthy"}
        elif self.path == "/health/ready":
            status = 200 if ready else 503
            payload = {"status": "ready" if ready else "not_ready", "broker": "up" if ready else "down"}
        else:
            status = 404
            payload = {"error": "not_found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


def start_health_server() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("0.0.0.0", HEALTH_PORT), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def append_outbox(line: str) -> None:
    OUTBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTBOX_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", default=os.getenv("HOSTNAME", "w1"))
    parser.add_argument("--fail-rate", type=float, default=0.0)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s | %(levelname)s | notifier-{args.worker_id} | %(message)s",
    )
    logger = logging.getLogger(f"notifier-{args.worker_id}")
    rng = random.Random()

    health_server = start_health_server()
    conn = None

    def handle_shutdown(signum, frame) -> None:
        set_alive(False)
        set_broker_ready(False)
        if conn is not None and conn.is_open:
            try:
                conn.add_callback_threadsafe(lambda: conn.channel().stop_consuming())
            except Exception:
                pass

    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    sent_count = 0
    retry_count = 0

    try:
        conn = get_connection()
        ch = conn.channel()
        setup_topology(ch)
        ch.basic_qos(prefetch_count=1)
        set_broker_ready(True)

        def on_message(ch, method, properties, body: bytes) -> None:
            nonlocal sent_count, retry_count
            msg_id = properties.message_id if properties and properties.message_id else "missing-id"
            headers = (properties.headers if properties and properties.headers else {}) or {}
            retries = int(headers.get("x-retries", 0))

            try:
                data = json.loads(body.decode("utf-8"))["data"]
                exam_id, students, course, date_str = (
                    data["exam_id"],
                    data["students"],
                    data["course"],
                    data["date"],
                )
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
                    send_to_dlq(ch, body, msg_id, "max_retries_exceeded", NOTIFIER_QUEUE, retries)
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    return

                backoff_sec = 0.5 * (2 ** (next_retry - 1))
                time.sleep(backoff_sec)
                publish_event(ROUTING_KEY, data, message_id=msg_id, retries=next_retry)
                ch.basic_ack(delivery_tag=method.delivery_tag)
                return

            for s in students:
                append_outbox(
                    f"worker={args.worker_id} msg_id={msg_id} exam_id={exam_id} "
                    f"to={s} course={course} date={date_str}"
                )
                sent_count += 1

            store.mark_seen(msg_id)
            logger.info("SENT message_id=%s exam_id=%s total_sent=%d", msg_id, exam_id, sent_count)
            ch.basic_ack(delivery_tag=method.delivery_tag)

        ch.basic_consume(queue=NOTIFIER_QUEUE, on_message_callback=on_message)
        logger.info("Notifier %s started", args.worker_id)
        ch.start_consuming()
    finally:
        set_alive(False)
        set_broker_ready(False)
        if conn is not None and conn.is_open:
            try:
                conn.close()
            except Exception:
                pass
        try:
            health_server.shutdown()
            health_server.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    main()

