# Lab Assignment 2: A Campus Room Booking Service

## 1. API Design Table
| Method | URI | Request Body | Success Status Code | Error Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/rooms` | `{"id": "str", "building": "str", "capacity": int}` | `201 Created` | `422` (Invalid Data), `409` (Conflict) |
| `GET` | `/rooms` | None | `200 OK` | - |
| `POST` | `/bookings` | `{"id": "str", "room_id": "str", "day": "str", "start_hour": int, "end_hour": int, "purpose": "str"}` | `201 Created` | `422` (Invalid/Hours), `404` (Room not found), `409` (Conflict / Overlap) |
| `GET` | `/bookings` | None | `200 OK` | - |
| `DELETE` | `/bookings/{id}` | None | `200 OK` | `404` (Not found) |

## 2. Step 4: Safe to Retry (Idempotency) Design
To make booking creation safe to retry (in case a network reply is lost and the client repeats the exact same request):
- We allow the client to optionally provide an explicit booking `id` in the request body.
- If the server receives a request with an `id` that already exists in the `bookings_db`, it treats it as an idempotent retry and returns the existing booking record safely with `201 Created` (or `200 OK`), without creating a duplicate booking entry.