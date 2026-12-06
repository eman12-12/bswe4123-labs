"""Room Booking Service with optional delay middleware."""
import asyncio
import os
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

app = FastAPI(title="Room Booking Service")

# Delay simulation for Assignment 3
DELAY = float(os.getenv("ROOM_BOOKING_DELAY", "0"))

@app.middleware("http")
async def slow_down(request: Request, call_next):
    if DELAY > 0:
        await asyncio.sleep(DELAY)
    return await call_next(request)

class Room(BaseModel):
    id: str
    building: str
    capacity: int

rooms_db = {}
bookings_db = {}

@app.post("/rooms", status_code=201)
def create_room(room: Room):
    if room.id in rooms_db:
        raise HTTPException(409, "Room already exists")
    rooms_db[room.id] = room.dict()
    return room

@app.get("/rooms")
def get_rooms():
    return list(rooms_db.values())

class BookingRequest(BaseModel):
    id: str
    room_id: str
    day: str
    start_hour: int
    end_hour: int
    purpose: str

@app.post("/bookings", status_code=201)
def create_booking(booking: BookingRequest):
    if booking.id in bookings_db:
        return bookings_db[booking.id]
    if booking.room_id not in rooms_db:
        raise HTTPException(404, "Room not found")
    
    for b in bookings_db.values():
        if b["room_id"] == booking.room_id and b["day"] == booking.day:
            if not (booking.end_hour <= b["start_hour"] or booking.start_hour >= b["end_hour"]):
                raise HTTPException(409, "Room is already booked at this time")
                
    bookings_db[booking.id] = booking.dict()
    return booking

@app.get("/bookings")
def get_bookings():
    return list(bookings_db.values())