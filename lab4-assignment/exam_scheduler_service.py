import os
import time
import uuid
import json
import logging
from datetime import date
import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, field_validator, model_validator

# إعداد الـ Logging بصيغة JSON
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("exam_scheduler")

ROOM_BOOKING_URL = os.getenv("ROOM_BOOKING_URL", "http://localhost:8001")
TIMEOUT = float(os.getenv("ROOM_BOOKING_TIMEOUT", "2.0"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

app = FastAPI(title="Exam Scheduler Service")
client = httpx.Client(base_url=ROOM_BOOKING_URL, timeout=TIMEOUT)

class ExamRequest(BaseModel):
    id: str = Field(..., pattern=r"^EXAM-\d+$")
    course_code: str = Field(..., pattern=r"^[A-Z]{2,4}\d{3}$")
    day: str
    start_hour: int
    end_hour: int
    number_of_students: int = Field(..., ge=1, le=500)

    @field_validator('day')
    @classmethod
    def validate_date_not_in_past(cls, v: str) -> str:
        try:
            exam_date = date.fromisoformat(v)
            if exam_date < date.today():
                raise ValueError("Exam date cannot be in the past.")
        except ValueError as e:
            if "in the past" in str(e):
                raise e
            raise ValueError("Invalid date format. Use YYYY-MM-DD.")
        return v

    @model_validator(mode='after')
    def validate_hours(self):
        if self.end_hour <= self.start_hour:
            raise ValueError("end_hour must be strictly after start_hour.")
        return self

@app.middleware("http")
async def add_request_id_and_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    
    start_time = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000

    log_data = {
        "service": "Exam Scheduler Service",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status_code": response.status_code,
        "duration_ms": round(duration_ms, 2)
    }
    logger.info(json.dumps(log_data))

    response.headers["X-Request-ID"] = request_id
    return response

def call_room_booking_with_retry(method: str, endpoint: str, request_id: str, json_data=None):
    delay = 0.5
    headers = {"X-Request-ID": request_id}
    
    for attempt in range(1, MAX_RETRIES + 2):
        try:
            if method == "GET":
                response = client.get(endpoint, headers=headers)
            elif method == "POST":
                response = client.post(endpoint, json=json_data, headers=headers)
            else:
                raise ValueError("Unsupported method")
            
            if response.status_code in [404, 409, 422]:
                return response
            
            if response.status_code >= 500:
                response.raise_for_status()
                
            return response
        except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as e:
            if attempt > MAX_RETRIES:
                if isinstance(e, httpx.TimeoutException):
                    raise HTTPException(504, "Room Booking Service is too slow (Timeout)")
                raise HTTPException(503, "Room Booking Service is unavailable")
            time.sleep(delay)
            delay *= 2

@app.get("/config")
def config():
    return {
        "room_booking_url": ROOM_BOOKING_URL,
        "timeout_seconds": TIMEOUT,
        "max_retries": MAX_RETRIES
    }

@app.post("/exams", status_code=201)
def schedule_exam(exam: ExamRequest, request: Request):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    
    response = call_room_booking_with_retry("GET", "/rooms", request_id)
    if response.status_code != 200:
        raise HTTPException(response.status_code, "Failed to fetch rooms")
    
    rooms = response.json()
    suitable_rooms = [r for r in rooms if r["capacity"] >= exam.number_of_students]
    if not suitable_rooms:
        raise HTTPException(409, "No free room is large enough for the students")
    
    suitable_rooms.sort(key=lambda x: x["capacity"])
    
    for room in suitable_rooms:
        booking_payload = {
            "id": f"booking-{exam.id}-{room['id']}",
            "room_id": room["id"],
            "day": exam.day,
            "start_hour": exam.start_hour,
            "end_hour": exam.end_hour,
            "purpose": f"Exam for {exam.course_code}"
        }
        
        book_res = call_room_booking_with_retry("POST", "/bookings", request_id, json_data=booking_payload)
        
        if book_res.status_code == 201:
            return {
                "request_id": request_id,
                "exam_id": exam.id,
                "course_code": exam.course_code,
                "booked_room": room
            }
        elif book_res.status_code in [409, 422]:
            continue
        else:
            raise HTTPException(book_res.status_code, book_res.text)
            
    raise HTTPException(409, "No free room is available at this time")