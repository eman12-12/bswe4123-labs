from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from typing import List, Optional
import uuid

app = FastAPI(title="Campus Room Booking Service", version="1.0")

# --- Pydantic Models ---

class RoomCreate(BaseModel):
    id: str = Field(..., description="Room ID, e.g., B205")
    building: str
    capacity: int = Field(..., gt=0, description="Capacity must be greater than 0")

class Room(RoomCreate):
    pass

class BookingCreate(BaseModel):
    id: Optional[str] = Field(None, description="Client-chosen ID for safe retry / idempotency (Step 4)")
    room_id: str
    day: str = Field(..., description="Date in YYYY-MM-DD format")
    start_hour: int = Field(..., ge=8, le=20, description="Start hour between 8 and 20")
    end_hour: int = Field(..., ge=8, le=20, description="End hour between 8 and 20")
    purpose: str

    @model_validator(mode='after')
    def validate_hours(self):
        if self.end_hour <= self.start_hour:
            raise ValueError('End hour must be strictly greater than start hour')
        return self

class Booking(BaseModel):
    id: str
    room_id: str
    day: str
    start_hour: int
    end_hour: int
    purpose: str

# --- In-Memory Database ---
rooms_db = {}
bookings_db = {}

# --- Room Endpoints ---

@app.post("/rooms", response_model=Room, status_code=status.HTTP_201_CREATED)
def create_room(room: RoomCreate):
    if room.id in rooms_db:
        raise HTTPException(status_code=409, detail="Room with this ID already exists")
    rooms_db[room.id] = room.dict()
    return room

@app.get("/rooms", response_model=List[Room])
def get_rooms():
    return list(rooms_db.values())

# --- Booking Endpoints ---

@app.post("/bookings", response_model=Booking, status_code=status.HTTP_201_CREATED)
def create_booking(booking_data: BookingCreate):
    # 1. Check if room exists -> 404 Not Found
    if booking_data.room_id not in rooms_db:
        raise HTTPException(status_code=404, detail="Room not found")

    # 2. Step 4: Handle Safe Retry / Idempotency
    # If client provided an ID and it already exists, return it safely without duplicating
    if booking_data.id and booking_data.id in bookings_db:
        return Booking(**bookings_db[booking_data.id])

    # Assign ID if not provided by client
    b_id = booking_data.id if booking_data.id else str(uuid.uuid4())

    if b_id in bookings_db:
        raise HTTPException(status_code=409, detail="Booking with this ID already exists")

    # 3. Check for Overlapping Bookings -> 409 Conflict
    # Rule: two bookings of the same room on the same day must never overlap.
    for b in bookings_db.values():
        if b["room_id"] == booking_data.room_id and b["day"] == booking_data.day:
            existing_start = b["start_hour"]
            existing_end = b["end_hour"]
            new_start = booking_data.start_hour
            new_end = booking_data.end_hour

            # Overlap condition: not (new ends before existing starts OR new starts after existing ends)
            if not (new_end <= existing_start or new_start >= existing_end):
                raise HTTPException(
                    status_code=409, 
                    detail="Conflict: Booking time overlaps with an existing booking in this room."
                )

    # Save and return new booking
    new_booking = Booking(
        id=b_id,
        room_id=booking_data.room_id,
        day=booking_data.day,
        start_hour=booking_data.start_hour,
        end_hour=booking_data.end_hour,
        purpose=booking_data.purpose
    )
    bookings_db[b_id] = new_booking.dict()
    return new_booking

@app.get("/bookings", response_model=List[Booking])
def get_bookings():
    return list(bookings_db.values())

@app.delete("/bookings/{booking_id}", status_code=status.HTTP_200_OK)
def delete_booking(booking_id: str):
    if booking_id not in bookings_db:
        raise HTTPException(status_code=404, detail="Booking not found")
    del bookings_db[booking_id]
    return {"message": "Booking deleted successfully"}