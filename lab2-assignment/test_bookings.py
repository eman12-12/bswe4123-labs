import httpx

BASE_URL = "http://127.0.0.1:8000"

def test_api():
    print("=== Starting API Tests ===")

    # 1. Test Create Room (Success)
    room_data = {"id": "B205", "building": "Main Building", "capacity": 30}
    response = httpx.post(f"{BASE_URL}/rooms", json=room_data)
    print(f"Create Room (B205): Status {response.status_code}")
    print(response.json())

    # 2. Test Create Room - Conflict (409) - Already exists
    response = httpx.post(f"{BASE_URL}/rooms", json=room_data)
    print(f"Create Duplicate Room (409 expected): Status {response.status_code}")

    # 3. Test Invalid Room Data - Unprocessable Entity (422) - Capacity <= 0
    invalid_room = {"id": "B206", "building": "Main", "capacity": 0}
    response = httpx.post(f"{BASE_URL}/rooms", json=invalid_room)
    print(f"Invalid Room Data (422 expected): Status {response.status_code}")

    # 4. Test Create Booking (Success)
    booking_data = {
        "id": "book-001",
        "room_id": "B205",
        "day": "2026-12-01",
        "start_hour": 10,
        "end_hour": 12,
        "purpose": "Study Group"
    }
    response = httpx.post(f"{BASE_URL}/bookings", json=booking_data)
    print(f"Create Booking (Success): Status {response.status_code}")
    print(response.json())

    # 5. Test Step 4: Safe Retry / Idempotency (Sending the exact same request again)
    response = httpx.post(f"{BASE_URL}/bookings", json=booking_data)
    print(f"Retry Same Booking (Idempotency check): Status {response.status_code}")
    print(response.json())

    # 6. Test Booking Conflict (409) - Overlapping time on same room/day
    overlapping_booking = {
        "id": "book-002",
        "room_id": "B205",
        "day": "2026-12-01",
        "start_hour": 11,
        "end_hour": 13,
        "purpose": "Overlap Meeting"
    }
    response = httpx.post(f"{BASE_URL}/bookings", json=overlapping_booking)
    print(f"Overlapping Booking (409 expected): Status {response.status_code}")

    # 7. Test Booking with Unknown Room (404)
    unknown_room_booking = {
        "id": "book-003",
        "room_id": "X999",
        "day": "2026-12-01",
        "start_hour": 14,
        "end_hour": 15,
        "purpose": "Test"
    }
    response = httpx.post(f"{BASE_URL}/bookings", json=unknown_room_booking)
    print(f"Unknown Room Booking (404 expected): Status {response.status_code}")

    # 8. Test Invalid Booking Hours (422) - End hour before start hour
    invalid_hours_booking = {
        "id": "book-004",
        "room_id": "B205",
        "day": "2026-12-01",
        "start_hour": 14,
        "end_hour": 12,
        "purpose": "Invalid Time"
    }
    response = httpx.post(f"{BASE_URL}/bookings", json=invalid_hours_booking)
    print(f"Invalid Hours Booking (422 expected): Status {response.status_code}")

    print("=== Tests Finished ===")

if __name__ == "__main__":
    test_api()