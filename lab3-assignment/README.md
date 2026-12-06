 Lab Assignment 3: The Exam Scheduler Service

1. API Design Table
| Method | Endpoint | Request Body | Success Status Code | Error Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| GET | `/config` | None | `200 OK` | - |
| POST | `/exams` | Exam Details (id, course_code, day, hours, students count) | `201 Created` | `409` (Conflict), `503` (Service Unavailable) |

 2. How to Run Both Services
Open two terminal windows from the `lab3-assignment` folder and run:

- Room Booking Service:
  ```bash
  uvicorn room_booking_service:app --port 8001

```

Exam Scheduler Service:
```bash
uvicorn exam_scheduler_service:app --port 8002


  3. Retry Mechanism & Idempotency
  The Exam Scheduler Service implements Exponential Backoff (retrying after 0.5s, 1s, 2s) upon encountering 5xx errors, timeouts, or connection failures.
  
It never retries on 404 or 409 because those are logical client/business conflicts rather than transient network errors.

4. Performance & Delay Trade-off
| Delay (s) | Timeout (s) | Status Code | Response Time | Trade-off Description |
| :--- | :--- | :--- | :--- | :--- |
| 0.0 | 2.0 | 201 Created | ~0.05s | Fast response, no delays, ideal for normal operations. |
| 1.0 | 2.0 | 201 Created | ~1.05s | Waiting time increases slightly to accommodate server delay. |
| 3.0 | 1.0 | 503 Service | ~1.00s | The timeout aborts the request early, returning 503 to protect the client from hanging indefinitely. |ِ