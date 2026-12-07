# Lab Assignment 5: A Safe Client for the Exams Office

This repository contains the implementation of a reliable command-line client (`exams.py`) and a backend service (`main.py`) supporting `Idempotency-Key` to safely handle network interruptions and retries without double-booking exams.

## How to Run Everything

1. **Start the Backend Service:**
   ```bash
   uvicorn main:app --reload --port 8000

```

2. **Run Client Commands:**
* List available rooms:



```bash
python exams.py rooms

```

* Schedule a single exam:

```bash
python exams.py schedule --exam-id EXAM101 --room RoomA --time 2026-06-10T09:00:00 --idempotency-key key-101

```

* Show booking details:

```bash
python exams.py show --exam-id EXAM101

```

* Run batch scheduling:

```bash
python exams.py schedule-batch --file exams.csv

```

## Step 3 & 4 Results: Counts and Latency Analysis

### Batch Execution Counts (Idempotency & Recovery Test)

* **First Run (New):** 30
* **Second Run (Replayed):** 30
* **Rejected Exams:** 0
* **Unknown / Failed:** 0

### Latency Percentiles ($p50$ & $p95$)

* **First Run (New Exams):**
* Client Latency $\rightarrow$ $p50$: 30.73 ms | $p95$: 32.82 ms
* Exam Scheduler $\rightarrow$ $p50$: 6.45 ms | $p95$: 7.25 ms
* Room Booking Svc $\rightarrow$ $p50$: 5.28 ms | $p95$: 5.75 ms


* **Second Run (Replayed Exams):**
* Client Latency $\rightarrow$ $p50$: 15.21 ms | $p95$: 29.13 ms
* Exam Scheduler $\rightarrow$ $p50$: 1.15 ms | $p95$: 1.86 ms



### Explanation of Performance Differences

* **Client vs. Services:** Client latency is higher due to network overhead, HTTP request/response serialization, and local socket management.
* **New vs. Replayed:** Replayed requests execute significantly faster on the Exam Scheduler (dropping from ~6.45ms to ~1.15ms for $p50$) because the server bypasses downstream room booking checks and immediately returns the cached response associated with the `Idempotency-Key`.

## Trail of an Exam with Lost First Reply

When a client sends a request (e.g., `EXAM101`) with an `Idempotency-Key` and experiences a network failure before receiving the response, the safe client retries using the exact same key. The backend service identifies the existing key in its store, ensures no duplicate booking is created, and returns the original outcome safely.


