import time
from fastapi import FastAPI

app = FastAPI(title="Lab 1 Assignment Service")
start_time = time.time()

@app.get("/health")
def health():
    uptime_seconds = int(time.time() - start_time)
    return {
        "status": "ok",
        "uptime_seconds": uptime_seconds
    }
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8002)
