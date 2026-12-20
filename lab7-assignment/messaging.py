import json
import os
import time
import uuid
import pika

EXCHANGE_NAME = "exam.events"
EXCHANGE_TYPE = "topic"
ROUTING_KEY = "exam.scheduled"
NOTIFIER_QUEUE = "exam.notifier.q"
DLQ_QUEUE = "exam.dlq.q"


def get_rabbitmq_url() -> str:
    return os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/%2F")


def get_connection(retries: int = 10, delay: float = 2.0) -> pika.BlockingConnection:
    params = pika.URLParameters(get_rabbitmq_url())
    last_err = None
    for _ in range(retries):
        try:
            return pika.BlockingConnection(params)
        except Exception as exc:
            last_err = exc
            time.sleep(delay)
    raise RuntimeError(f"Failed to connect to RabbitMQ: {last_err}")


def setup_topology(channel: pika.adapters.blocking_connection.BlockingChannel) -> None:
    channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
    channel.queue_declare(queue=DLQ_QUEUE, durable=True)
    channel.queue_declare(queue=NOTIFIER_QUEUE, durable=True)
    channel.queue_bind(exchange=EXCHANGE_NAME, queue=NOTIFIER_QUEUE, routing_key=ROUTING_KEY)


def publish_event(
    routing_key: str,
    payload: dict,
    message_id: str | None = None,
    retries: int = 0,
) -> str:
    msg_id = message_id or str(uuid.uuid4())
    envelope = {"message_id": msg_id, "data": payload}
    body = json.dumps(envelope).encode("utf-8")

    conn = get_connection()
    try:
        ch = conn.channel()
        setup_topology(ch)
        props = pika.BasicProperties(
            message_id=msg_id,
            delivery_mode=2,
            content_type="application/json",
            headers={"x-retries": retries},
        )
        ch.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=routing_key,
            body=body,
            properties=props,
        )
        return msg_id
    finally:
        if conn.is_open:
            conn.close()


def send_to_dlq(
    channel: pika.adapters.blocking_connection.BlockingChannel,
    body: bytes,
    message_id: str,
    reason: str,
    source_queue: str,
    retries: int,
) -> None:
    setup_topology(channel)
    props = pika.BasicProperties(
        message_id=message_id,
        delivery_mode=2,
        content_type="application/json",
        headers={
            "x-dlq-reason": reason,
            "x-source-queue": source_queue,
            "x-retries": retries,
        },
    )
    channel.basic_publish(
        exchange="",
        routing_key=DLQ_QUEUE,
        body=body,
        properties=props,
    )