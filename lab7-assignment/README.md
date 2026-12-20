# Lab Assignment 7: The Exam System in One Command

## One-Command Startup

```bash
docker compose up -d --build
```

## Current Services Status (`docker compose ps`)

```text
NAME                            IMAGE                    COMMAND                  SERVICE    CREATED          STATUS                    PORTS
exam-rabbitmq                   rabbitmq:3.13-management "docker-entrypoint.s..." rabbitmq   31 minutes ago   Up 31 minutes (healthy)   0.0.0.0:5672->5672/tcp, 127.0.0.1:15672->15672/tcp
lab7-assignment-notifier-1      lab7-assignment-notifier "python notifier.py"     notifier   31 minutes ago   Up 30 minutes (healthy)
lab7-assignment-notifier-2      lab7-assignment-notifier "python notifier.py"     notifier   31 minutes ago   Up 30 minutes (healthy)
lab7-assignment-notifier-3      lab7-assignment-notifier "python notifier.py"     notifier   31 minutes ago   Up 30 minutes (healthy)
lab7-assignment-timetable-1     lab7-assignment-timetable "python timetable.py"   timetable  31 minutes ago   Up 30 minutes
```

## Step 1: Dockerfiles, Build Reuse & Non-Root Execution

- **Layer caching & `.dockerignore`**: Libraries are installed before copying application code, and unnecessary files are excluded via `.dockerignore`.
- **Non-root user**: Containers are configured to run as a non-root user rather than `root`.
-- **Measurements to fill in before submission**:
  - Final image sizes (`docker images`): `lab7-assignment-notifier:latest` (`180MB` disk / `43.7MB` content), `lab7-assignment-timetable:latest` (`180MB` disk / `43.7MB` content), `rabbitmq:3.13-management` (`392MB` disk / `118MB` content)[cite: 2].
  - Rebuild duration after editing one `.py` file: pending (`Measure-Command { docker compose build notifier }` لم تظهر نتيجته بعد)[cite: 2, 3].

## Step 2: Compose Networking & Configuration

- Services are defined in `docker-compose.yml` with environment configuration loaded from a single env file (`.env`).
- Inter-service communication uses Docker service names (e.g., `rabbitmq`) via `RABBITMQ_URL` (`amqp://guest:guest@rabbitmq:5672/%2F`), with no hardcoded container IPs or cross-service `localhost`.
- RabbitMQ management UI and scheduler/booking endpoints (where applicable) are published on the host.

## Step 3: Health Checks, Startup Order & Recovery

- Health endpoints (`/health/live`, `/health/ready`) and `depends_on` with `condition: service_healthy` govern startup order, while consumers retry RabbitMQ connections with backoff.
- **Room Booking Service stop/recovery test**: Record the service status and logs before stopping, while stopped, and after restarting the service (to be filled from your terminal capture).

## Step 4: Scaling (`notifier=3`) & 30-Exam Distribution

Published 30 test messages (`exam-001` through `exam-030`, `EX-001` through `EX-030`) via `scheduler_publisher.py` against `exam.events` (`exam.scheduled` -> `exam.notifier.q`).

| Service Instance | Messages Counted in Log Filter | Observed Behavior |
| --- | --- | --- |
| `notifier-1` | 8 | Competing consumer on `exam.notifier.q` |
| `notifier-2` | 8 | Competing consumer on `exam.notifier.q` |
| `notifier-3` | 8 | Competing consumer on `exam.notifier.q` |

### Findings from the Run

- **Queue sharing & idempotency**: `exam.events` is bound only to `exam.notifier.q`, and `timetable.py` consumes from `NOTIFIER_QUEUE`, so `timetable` acts as a competing consumer rather than receiving its own isolated copy. In addition, `notifier` logs showed `total_sent` incrementing in steps of `+2` on repeated/duplicate deliveries, indicating missing shared/cross-replica idempotency enforcement on the notifier path.
- **Can Room Booking Service run as 3 replicas today?** No — not safely as-is. Scaling to 3 replicas requires shared database transactions/unique constraints, idempotency keys, distributed locking, and stateless session handling.