import json
import os
import uuid
import pika

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")

EXCHANGE_NAME = "exams.topic"
ROUTING_KEY = "exam.scheduled"

NOTIFIER_QUEUE = "notifier.exam_scheduled"
TIMETABLE_QUEUE = "timetable.exam_scheduled"
DLQ_QUEUE = "exams.dlq"


def get_connection() -> pika.BlockingConnection:
    params = pika.URLParameters(RABBITMQ_URL)
    params.heartbeat = 60
    params.blocked_connection_timeout = 30
    return pika.BlockingConnection(params)


def setup_topology(channel: pika.adapters.blocking_connection.BlockingChannel) -> None:
    channel.exchange_declare(
        exchange=EXCHANGE_NAME,
        exchange_type="topic",
        durable=True,
    )

    channel.queue_declare(queue=DLQ_QUEUE, durable=True)

    channel.queue_declare(queue=NOTIFIER_QUEUE, durable=True)
    channel.queue_bind(
        exchange=EXCHANGE_NAME,
        queue=NOTIFIER_QUEUE,
        routing_key="exam.*",
    )

    channel.queue_declare(queue=TIMETABLE_QUEUE, durable=True)
    channel.queue_bind(
        exchange=EXCHANGE_NAME,
        queue=TIMETABLE_QUEUE,
        routing_key="exam.*",
    )


def publish_event(
    routing_key: str,
    payload: dict,
    message_id: str | None = None,
    retries: int = 0,
    malformed_raw: bytes | None = None,
) -> str:
    msg_id = message_id or str(uuid.uuid4())
    conn = get_connection()
    try:
        ch = conn.channel()
        setup_topology(ch)

        body = (
            malformed_raw
            if malformed_raw is not None
            else json.dumps(
                {"message_id": msg_id, "event": routing_key, "data": payload},
                ensure_ascii=False,
            ).encode("utf-8")
        )

        props = pika.BasicProperties(
            delivery_mode=2,  # persistent
            content_type="application/json",
            message_id=msg_id,
            headers={"x-retries": retries},
        )

        ch.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=routing_key,
            body=body,
            properties=props,
            mandatory=False,
        )
        return msg_id
    finally:
        conn.close()


def send_to_dlq(
    ch: pika.adapters.blocking_connection.BlockingChannel,
    body: bytes,
    message_id: str,
    reason: str,
    source_queue: str,
    retries: int,
) -> None:
    ch.queue_declare(queue=DLQ_QUEUE, durable=True)
    props = pika.BasicProperties(
        delivery_mode=2,
        content_type="application/json",
        message_id=message_id,
        headers={
            "x-reason": reason,
            "x-source-queue": source_queue,
            "x-retries": retries,
        },
    )
    ch.basic_publish(
        exchange="",
        routing_key=DLQ_QUEUE,
        body=body,
        properties=props,
    )