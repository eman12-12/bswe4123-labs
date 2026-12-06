"""Exam Scheduler Service: calls Room Booking Service with exponential backoff retries."""
import os
import time
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOM_BOOKING_URL = os.getenv("ROOM_BOOKING_URL", "http://localhost:8001")
TIMEOUT = float(os.getenv("ROOM_BOOKING_TIMEOUT", "2.0"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

app = FastAPI(title="Exam Scheduler Service")
client = httpx.Client(base_url=ROOM_BOOKING_URL, timeout=TIMEOUT)

class ExamRequest(BaseModel):
    id: str
    course_code: str
    day: str
    start_hour: int
    end_hour: int
    number_of_students: int

def call_room_booking_with_retry(method: str, endpoint: str, json_data=None):
    delay = 0.5
    for attempt in range(MAX_RETRIES + 1):
        try:
            if method == "GET":
                response = client.get(endpoint)
            elif method == "POST":
                response = client.post(endpoint, json=json_data)
            else:
                raise ValueError("Unsupported method")
            
            if response.status_code == 404 or response.status_code == 409:
                return response
            
            if response.status_code >= 500:
                response.raise_for_status()
                
            return response
        except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as e:
            if attempt == MAX_RETRIES:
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
def schedule_exam(exam: ExamRequest):
    response = call_room_booking_with_retry("GET", "/rooms")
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
        
        book_res = call_room_booking_with_retry("POST", "/bookings", json_data=booking_payload)
        
        if book_res.status_code == 201:
            return {
                "exam_id": exam.id,
                "course_code": exam.course_code,
                "booked_room": room
            }
        elif book_res.status_code == 409:
            continue
        else:
            raise HTTPException(book_res.status_code, book_res.text)
            
    raise HTTPException(409, "No free room is available at this time")