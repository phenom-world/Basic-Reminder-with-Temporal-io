from temporalio import activity
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


@activity.defn
async def send_activity(message: str, channel: str) -> None:
    if "FAIL" in message:
        raise RuntimeError(f"Simulated failure for message: {message}")

    timestamp = datetime.now(timezone.utc).isoformat()

    if channel == "log":
        logger.info(f"[{timestamp}] Reminder: {message}")
        print(f"[{timestamp}] Reminder: {message}")
    elif channel == "file":
        with open("sent_reminders.log", "a") as f:
            f.write(f"[{timestamp}] {message}\n")
        logger.info(f"[{timestamp}] Reminder written to file: {message}")
