import time
import httpx

SERVICES = [
    "http://localhost:8002"
]

def check_services():
    with httpx.Client(timeout=1.0) as client:
        for url in SERVICES:
            start = time.perf_counter()
            try:
                response = client.get(f"{url}/health")
                duration_ms = (time.perf_counter() - start) * 1000

                if response.status_code == 200:
                    if duration_ms > 500:
                        print(f"[{url}] -> SLOW ({duration_ms:.1f} ms)")
                    else:
                        print(f"[{url}] -> UP ({duration_ms:.1f} ms)")
                else:
                    print(f"[{url}] -> DOWN (Status code: {response.status_code})")

            except (httpx.TimeoutException, httpx.ConnectError):
                print(f"[{url}] -> DOWN (Not responding or unreachable)")

if __name__ == "__main__":
    print("Starting Health Monitor... Press Ctrl+C to stop.")
    try:
        while True:
            print(f"\n--- Check at {time.strftime('%H:%M:%S')} ---")
            check_services()
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nMonitor stopped.")
