Lab Assignment 4: Making the Exam Scheduler Observable

 1. How to Run Both Services
Open two separate terminal windows in the `lab4-assignment` folder and run:

- **Terminal 1 (Room Booking Service):**
  ```bash
  uvicorn room_booking_service:app --port 8001

  Terminal 2 (Exam Scheduler Service):
  uvicorn exam_scheduler_service:app --port 8000

  2. API Design & Status Codes Table (Step 3)
  Status Code    Situation / Error Type  What the System / Office Should Do Next
  201 Created  Exam scheduled and room booked successfully Proceed with confirming the exam schedule to students and faculty.
  409 Conflict Room capacity is insufficient or room is already booked for the time slot.The scheduler tries alternative available rooms or notifies that no room is free
  422 Unprocessable Entity Validation failed (e.g., past date, end hour before start hour, students > 500).Fix the input payload parameters and resend the request
  502 Bad Gateway Room Booking Service returned an invalid or error response after retries.Check Room Booking logs and investigate internal database or logic faults
  503 Service Unavailable Room Booking Service is down or unreachable after max retries.Alert system administrators and check network connectivity or service status
  504 Gateway Timeout  Room Booking Service took too long to respond (Timeout)
  Inspect network latency, optimize database queries, or increase timeout 
  thresholds

  3. Simulation Results & Metrics (Step 4)
  Failure Rate configured: 0.3
  Total Requests Sent: 50 exam requests
  p50 Latency: 2088.74 ms
  p95 Latency: 2101.62 ms

  4. Request ID & Observability Trail
  Using a unique request_id passed via HTTP headers (X-Request-ID) across both services allowed us to:
  Correlate logs between Exam Scheduler Service and Room Booking Service.
  Track every retry attempt and its specific reason (simulated_failure or timeout) under the exact same transaction trace.
