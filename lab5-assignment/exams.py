import argparse
import csv
import json
import time
import uuid
import requests

BASE_URL = "http://127.0.0.1:8000"

def log_json(level, event, **kwargs):
    entry = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "service": "exams-client",
        "level": level,
        "event": event,
        **kwargs
    }
    print(json.dumps(entry), flush=True)

def percentile(data, p):
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * (p / 100.0)
    f = int(k)
    c = f + 1
    if c >= len(sorted_data):
        return sorted_data[f]
    return sorted_data[f] + (k - f) * (sorted_data[c] - sorted_data[f])

def cmd_rooms(args):
    req_id = str(uuid.uuid4())
    try:
        res = requests.get(f"{BASE_URL}/rooms", headers={"X-Request-ID": req_id}, timeout=5)
        log_json("INFO", "rooms_listed", request_id=req_id, status=res.status_code)
        if res.status_code == 200:
            print(f"[{req_id}] Rooms: {', '.join(res.json())}")
        else:
            print(f"[{req_id}] Error: {res.json()}")
    except requests.exceptions.RequestException:
        log_json("ERROR", "rooms_failed", request_id=req_id, outcome="unknown")
        print(f"[{req_id}] unknown")

def cmd_show(args):
    req_id = str(uuid.uuid4())
    try:
        res = requests.get(f"{BASE_URL}/exams/{args.exam_id}", headers={"X-Request-ID": req_id}, timeout=5)
        log_json("INFO", "exam_shown", request_id=req_id, exam_id=args.exam_id, status=res.status_code)
        if res.status_code == 200:
            print(f"[{req_id}] Booking: {res.json()}")
        else:
            print(f"[{req_id}] Validation/Error: {res.json()}")
    except requests.exceptions.RequestException:
        log_json("ERROR", "show_failed", request_id=req_id, exam_id=args.exam_id, outcome="unknown")
        print(f"[{req_id}] unknown")

def post_exam_with_retry(payload, idempotency_key, max_retries=2):
    req_id = str(uuid.uuid4())
    headers = {
        "X-Request-ID": req_id,
        "Idempotency-Key": idempotency_key
    }
    for attempt in range(max_retries + 1):
        try:
            start = time.perf_counter()
            res = requests.post(f"{BASE_URL}/exams", json=payload, headers=headers, timeout=5)
            client_ms = round((time.perf_counter() - start) * 1000, 2)
            sched_ms = float(res.headers.get("X-Scheduler-Duration-Ms", 0))
            return res, req_id, client_ms, sched_ms
        except requests.exceptions.RequestException:
            log_json("WARN", "retry_post", request_id=req_id, exam_id=payload["exam_id"], attempt=attempt + 1)
            if attempt == max_retries:
                return None, req_id, None, None
            time.sleep(0.2)

def cmd_schedule(args):
    key = args.idempotency_key or f"single-{args.exam_id}"
    payload = {"exam_id": args.exam_id, "room": args.room, "time": args.time}
    res, req_id, client_ms, _ = post_exam_with_retry(payload, key)

    if res is None:
        log_json("ERROR", "schedule_unknown", request_id=req_id, exam_id=args.exam_id)
        print(f"[{req_id}] Exam {args.exam_id}: unknown")
    elif res.status_code in (200, 201):
        data = res.json()
        state = "replayed" if data.get("replayed") else "new"
        log_json("INFO", "schedule_ok", request_id=req_id, exam_id=args.exam_id, state=state, client_ms=client_ms)
        print(f"[{req_id}] Exam {args.exam_id}: {state} ({data})")
    else:
        log_json("WARN", "schedule_rejected", request_id=req_id, exam_id=args.exam_id, status=res.status_code, detail=res.json())
        print(f"[{req_id}] Exam {args.exam_id} rejected: {res.json()}")

def cmd_schedule_batch(args):
    counts = {"new": 0, "replayed": 0, "rejected": 0, "unknown": 0}
    client_times, sched_times, room_times = [], [], []

    with open(args.file, mode="r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            exam_id = row["exam_id"]
            payload = {"exam_id": exam_id, "room": row["room"], "time": row["time"]}
            key = f"batch-{exam_id}"

            res, req_id, c_ms, s_ms = post_exam_with_retry(payload, key)
            if res is None:
                counts["unknown"] += 1
                log_json("ERROR", "batch_item_unknown", request_id=req_id, exam_id=exam_id)
                print(f"[{req_id}] {exam_id}: unknown")
            elif res.status_code in (200, 201):
                data = res.json()
                state = "replayed" if data.get("replayed") else "new"
                counts[state] += 1
                client_times.append(c_ms)
                sched_times.append(s_ms)
                room_times.append(float(data.get("room_service_ms", 0)))
                log_json("INFO", "batch_item_ok", request_id=req_id, exam_id=exam_id, state=state, client_ms=c_ms)
                print(f"[{req_id}] {exam_id}: {state}")
            else:
                counts["rejected"] += 1
                log_json("WARN", "batch_item_rejected", request_id=req_id, exam_id=exam_id, detail=res.json())
                print(f"[{req_id}] {exam_id}: rejected - {res.json()}")

    print("\n=== Batch Results ===")
    print(f"New: {counts['new']} | Replayed: {counts['replayed']} | Rejected: {counts['rejected']} | Unknown: {counts['unknown']}")
    print(f"Client Latency      -> p50: {percentile(client_times, 50):.2f} ms | p95: {percentile(client_times, 95):.2f} ms")
    print(f"Exam Scheduler      -> p50: {percentile(sched_times, 50):.2f} ms | p95: {percentile(sched_times, 95):.2f} ms")
    print(f"Room Booking Svc    -> p50: {percentile(room_times, 50):.2f} ms | p95: {percentile(room_times, 95):.2f} ms")

def main():
    parser = argparse.ArgumentParser(description="Safe Exams Office Client")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("rooms")

    p_sch = sub.add_parser("schedule")
    p_sch.add_argument("--exam-id", required=True)
    p_sch.add_argument("--room", required=True)
    p_sch.add_argument("--time", required=True)
    p_sch.add_argument("--idempotency-key")

    p_show = sub.add_parser("show")
    p_show.add_argument("--exam-id", required=True)

    p_batch = sub.add_parser("schedule-batch")
    p_batch.add_argument("--file", required=True)

    args = parser.parse_args()
    {"rooms": cmd_rooms, "schedule": cmd_schedule, "show": cmd_show, "schedule-batch": cmd_schedule_batch}[args.command](args)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBatch stopped halfway by user.")