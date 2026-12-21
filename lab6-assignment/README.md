# Lab 6 — Distributed Exam Scheduling & Notifications (RabbitMQ / AMQP)

## Overview
Event-driven exam scheduling and notification pipeline using RabbitMQ (`pika`), with a timetable consumer (`timetable.py`), worker consumers (`notifier.py`), a publisher (`scheduler_publisher.py`), and a reporting helper (`report_helper.py`).

## Broker & Environment Setup
- **Broker:** CloudAMQP (`lab6-exams`, `aardvark.lmq.cloudamqp.com`, TLS port `5671`, vhost/user `kprstjdm`)
- **Environment Variable:** `RABBITMQ_URL` (`amqps://...`)
- **Run Order:**
  1. `python timetable.py`
  2. `python notifier.py` (Worker 1)
  3. `python notifier.py` (Worker 2)
  4. `python scheduler_publisher.py 30`
  5. `python report_helper.py`

## 30-Exam Stress Test Results
- **Test Date:** 2026-12-21
- **Published Exams:** 30

| Metric | Value | Notes |
| :--- | :--- | :--- |
| Emails per worker | `{'w1': 60}` | Observed in this run (2 workers were started in the runbook) |
| Unique exams emailed | `30` | All 30 scheduled exams notified |
| Total email lines | `60` | 2 lines per exam |
| Timetable total exams | `30` | Matches published exam count |
| Duplicates | `{}` | No duplicate deliveries observed |
| DLQ sample count | `0` | No messages routed to dead-letter queue |

## Notes & Observations
- TLS connection to `aardvark.lmq.cloudamqp.com:5671` succeeded with `RABBITMQ_URL` configured in PowerShell.
- Dead-letter queue remained empty (`0` samples) with zero duplicates across all 30 exams.