# Lab Assignment 1: FastAPI Service & Health Monitor

## Overview
This repository contains the deliverables for Lab Assignment 1, consisting of a FastAPI web service (`service.py`) and a background monitoring script (`monitor.py`).

---

## Monitor Output Example
```text
--- Check at 18:21:05 ---
[http://localhost:8002] -> UP (12.4 ms)
[http://localhost:8002] -> SLOW (550.2 ms)
[http://localhost:8002] -> DOWN (Status code: 500)

Theoretical Explanations: Service States & Failure Thresholds
1. Service States
UP: The service is fully operational, returning an HTTP status code 200 OK, and responding within an acceptable performance threshold (under 500 milliseconds).
SLOW: The service is reachable and functional (200 OK), but its response latency exceeds the designated performance threshold (greater than 500 ms), indicating potential bottlenecks or heavy server load.
DOWN: The service is unreachable, unresponsive, or returning error status codes (such as 500 Internal Server Error or connection timeouts), indicating a failure or service outage.

2. Failure Thresholds & Monitoring
Latency Threshold: Set at 500 ms to differentiate between optimal performance and degraded service states.

Timeouts & Robustness: The monitoring client uses a strict timeout configuration (e.g., 1.0s) to prevent hanging threads and to quickly capture network or server failures, ensuring reliable health checks over regular intervals.
