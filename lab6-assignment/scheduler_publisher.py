import logging
import sys
import uuid
from datetime import datetime, timezone

from messaging import ROUTING_KEY, publish_event

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | scheduler | %(message)s",
)
logger = logging.getLogger("scheduler")


def schedule_exam(
    course: str,
    date_str: str,
    room: str,
    students: list[str],
    malformed: bool = False,
) -> dict:
    exam_id = f"EX-{uuid.uuid4().hex[:8]}"
    message_id = str(uuid.uuid4())
    payload = {
        "exam_id": exam_id,
        "course": course,
        "date": date_str,
        "room": room,
        "students": students,
        "scheduled_at": datetime.now(timezone.utc).isoformat(),
    }

    # الحجز يُسجَّل أولاً ولا يتعطل إذا سقط الـ broker
    logger.info("BOOKED exam_id=%s course=%s date=%s", exam_id, course, date_str)

    try:
        if malformed:
            publish_event(
                routing_key=ROUTING_KEY,
                payload={},
                message_id=message_id,
                malformed_raw=b"{invalid-json",
            )
            logger.warning("PUBLISHED malformed message_id=%s", message_id)
        else:
            publish_event(
                routing_key=ROUTING_KEY,
                payload=payload,
                message_id=message_id,
            )
            logger.info(
                "PUBLISHED exam.scheduled message_id=%s exam_id=%s",
                message_id,
                exam_id,
            )
    except Exception as exc:
        logger.error(
            "BROKER_DOWN exam_id=%s message_id=%s booked_kept=True err=%s",
            exam_id,
            message_id,
            exc,
        )

    return {"exam_id": exam_id, "message_id": message_id, "status": "scheduled"}


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 32
    inject_malformed = "--malformed" in sys.argv
    days = ["2026-12-25", "2026-12-26", "2026-12-27"]

    for i in range(count):
        schedule_exam(
            course=f"BSWE4123-{i + 1:02d}",
            date_str=days[i % len(days)],
            room=f"R-{(i % 5) + 101}",
            students=[f"stu{i + 1}a@up.edu", f"stu{i + 1}b@up.edu"],
            malformed=(inject_malformed and i == 0),
        )