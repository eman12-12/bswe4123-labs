# Lab 6: Event-Driven Exam Scheduling with RabbitMQ

## Overview
Asynchronous exam scheduling pipeline built with Python and `pika` over RabbitMQ. Booking remains decoupled from broker availability, while downstream consumers handle timetable updates, retries with backoff, idempotency, and dead-letter routing.

## Architecture
- **Exchange:** `exams.topic` (`topic`, durable)
- **Routing Key:** `exam.scheduled` (consumers bind with `exam.*`)
- **Queues (durable, manual `ack`):**
  - `timetable.exam_scheduled`: updates `data/timetable.json` once per exam/message.
  - `notifier.exam_scheduled`: shared across worker instances (`prefetch_count=1`) to send notifications with retry + exponential backoff.
  - `exams.dlq`: captures malformed payloads and messages exceeding `MAX_RETRIES`.
- **Idempotency & State:**
  - `IdempotencyStore` in `state_store.py` tracks processed `message_id` values (`seen_timetable.json`, `seen_notifier.json`) using atomic JSON writes.
  - `scheduler_publisher.py` publishes persistent messages (`delivery_mode=2`) with a unique `message_id` and preserves booking logs even if RabbitMQ is down.

## Project Structure
- `messaging.py`: connection factory, topology setup, publisher, and DLQ helper.
- `state_store.py`: atomic JSON writes and idempotency store.
- `scheduler_publisher.py`: exam booking and `exam.scheduled` publisher.
- `timetable.py`: idempotent timetable consumer.
- `notifier.py`: competing notification workers with retry/backoff and DLQ routing.
- `report_helper.py`: outbox, timetable, and DLQ inspection helper.

## Setup & Run (Pending RabbitMQ)
```powershell
python -m pip install pika
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

## 30-Exam Stress Test Results (Pending Execution)
| Metric | Value | Notes |
| --- | --- | --- |
| Total exams scheduled | | |
| Unique exams in `timetable.json` | | |
| Duplicate timetable entries | | |
| Total notification lines (`outbox_emails.log`) | | |
| Emails per worker (`w1` / `w2`) | | |
| Retry attempts observed | | |
| Messages routed to `exams.dlq` | | |

## Environment & Broker Limitation
- Local Docker/WSL 2 execution failed due to a kernel error.
- CloudAMQP (LavinMQ, `Loyal Lemming` plan) instances (`lab6-exams`, `lab6-test`) did not expose an `AMQP URL` or AMQP password in the dashboard, and `messaging.py` requires `pika.URLParameters(RABBITMQ_URL)`.
- All scripts (`timetable.py`, `notifier.py`, `scheduler_publisher.py`, `report_helper.py`) are implemented and verified statically, pending a reachable AMQP broker to run the 30-exam stress test.