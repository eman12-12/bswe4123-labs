import argparse
import json
from messaging import ROUTING_KEY, publish_event


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exam-id", required=True)
    parser.add_argument("--course", required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--students", required=True, help="JSON list, e.g. '[\"s1@u.edu\"]'")
    parser.add_argument("--message-id", default=None)
    args = parser.parse_args()

    payload = {
        "exam_id": args.exam_id,
        "course": args.course,
        "date": args.date,
        "students": json.loads(args.students),
    }
    msg_id = publish_event(ROUTING_KEY, payload, message_id=args.message_id)
    print(f"Published message_id={msg_id} exam_id={args.exam_id}")


if __name__ == "__main__":
    main()