import uuid
import time
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel
from typing import Optional

app = FastAPI()

idempotency_store = {}
exams_db = {}
rooms_list = ["RoomA", "RoomB", "RoomC"]

class ExamRequest(BaseModel):
    exam_id: str
    room: str
    time: str

@app.middleware("http")
async def add_process_time_and_req_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    start_time = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Scheduler-Duration-Ms"] = str(duration_ms)
    return response

@app.get("/rooms")
def get_rooms():
    return rooms_list

@app.post("/exams")
async def schedule_exam(
    exam: ExamRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")
):
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key header is required")

    # طريقة آمنة تعمل مع جميع إصدارات Pydantic
    exam_dict = exam.dict() if hasattr(exam, "dict") else exam.model_dump()

    if idempotency_key in idempotency_store:
        saved_record = idempotency_store[idempotency_key]
        if saved_record["body"] == exam_dict:
            replayed_res = dict(saved_record["response"])
            replayed_res["replayed"] = True
            return replayed_res
        else:
            raise HTTPException(status_code=422, detail="Idempotency key reused with different payload")

    if exam.room not in rooms_list:
        raise HTTPException(status_code=422, detail="Invalid room name")

    room_start = time.perf_counter()
    time.sleep(0.005)
    room_duration_ms = round((time.perf_counter() - room_start) * 1000, 2)

    exams_db[exam.exam_id] = exam_dict
    response_data = {
        "status": "success",
        "replayed": False,
        "exam_id": exam.exam_id,
        "room": exam.room,
        "time": exam.time,
        "room_service_ms": room_duration_ms
    }

    idempotency_store[idempotency_key] = {
        "body": exam_dict,
        "response": response_data
    }

    return response_data

@app.get("/exams/{exam_id}")
def get_exam(exam_id: str):
    if exam_id not in exams_db:
        raise HTTPException(status_code=404, detail="Exam not found")
    return exams_db[exam_id]