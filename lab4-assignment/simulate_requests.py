import httpx
import time

URL = "http://localhost:8000/exams"

def run_simulation():
    total_requests = 50
    success_count = 0
    durations = []

    print("Starting simulation of 50 exam requests...")
    for i in range(1, total_requests + 1):
        payload = {
            "id": f"EXAM-{i:03d}",
            "course_code": f"CS{100 + (i % 10)}",
            "day": "2026-07-01",
            "start_hour": 10,
            "end_hour": 12,
            "number_of_students": 30
        }
        
        start_t = time.time()
        try:
            response = httpx.post(URL, json=payload, timeout=15.0)
            duration = (time.time() - start_t) * 1000
            durations.append(duration)
            
            if response.status_code == 201:
                success_count += 1
        except Exception:
            pass

    if durations:
        durations.sort()
        p50 = durations[int(len(durations) * 0.5)]
        p95 = durations[int(len(durations) * 0.95)]
        print(f"\n--- Simulation Results ---")
        print(f"Total Successful: {success_count}/{total_requests}")
        print(f"p50 Latency: {p50:.2f} ms")
        print(f"p95 Latency: {p95:.2f} ms")

if __name__ == "__main__":
    run_simulation()