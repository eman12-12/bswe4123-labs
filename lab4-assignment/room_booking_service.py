import os
import time
import uuid
import json
import random
import logging
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

# إعداد الـ Logging بصيغة JSON
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("room_booking")

app = FastAPI(title="Room Booking Service")

# معدل الفشل المطلوب في النقطة 4 (مثلاً 0.3)
FAILURE_RATE = float(os.getenv("FAILURE_RATE", "0.3"))

# قاعدة بيانات وهمية للغرف والحجوزات
rooms_db = [
    {"id": "room-101", "capacity": 30},
    {"id": "room-102", "capacity": 100},
    {"id": "room-103", "capacity": 250},
    {"id": "room-104", "capacity": 500}
]

bookings_db = []

class BookingRequest(BaseModel):
    id: str
    room_id: str
    day: str
    start_hour: int
    end_hour: int
    purpose: str

@app.middleware("http")
async def add_request_id_and_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    
    start_time = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000

    log_data = {
        "service": "Room Booking Service",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status_code": response.status_code,
        "duration_ms": round(duration_ms, 2)
    }
    logger.info(json.dumps(log_data))

    response.headers["X-Request-ID"] = request_id
    return response

@app.get("/rooms")
def get_rooms(request: Request):
    request_id = request.headers.get("X-Request-ID", "unknown")
    
    # محاكاة الفشل العشوائي إذا طُلب بنسبة FAILURE_RATE
    if random.random() < FAILURE_RATE:
        logger.warning(json.dumps({
            "event": "simulated_failure",
            "request_id": request_id,
            "error": "Random simulated server error"
        }))
        raise HTTPException(status_code=500, detail="Simulated internal server error")
        
    return rooms_db

@app.post("/bookings", status_code=201)
def create_booking(booking: BookingRequest, request: Request):
    request_id = request.headers.get("X-Request-ID", "unknown")
    
    # محاكاة الفشل العشوائي لخدمة الحجز بنسبة FAILURE_RATE
    if random.random() < FAILURE_RATE:
        logger.warning(json.dumps({
            "event": "simulated_failure",
            "request_id": request_id,
            "error": "Random simulated booking failure"
        }))
        raise HTTPException(status_code=500, detail="Simulated room booking server error")

    # التحقق مما إذا كانت الغرفة محجوزة في نفس الوقت تقريباً
    for b in bookings_db:
        if b["room_id"] == booking.room_id and b["day"] == booking.day:
            if not (booking.end_hour <= b["start_hour"] or booking.start_hour >= b["end_hour"]):
                return HTTPException(status_code=409, detail="Room is already booked for this time slot")

    bookings_db.append(booking.dict())
    return {
        "request_id": request_id,
        "message": "Room booked successfully",
        "booking": booking
    }