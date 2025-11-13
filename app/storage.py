from datetime import datetime, timezone
from typing import Dict, List, Optional
from app.models import Reminder
import uuid


class Stroage:
    def __init__(self):
        self._reminders: Dict[str, Reminder] = {}

    def create(self, user_id: str, message: str, run_at: datetime, channel: str) -> Reminder:
        reminder_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        reminder = Reminder(
            id=reminder_id,
            user_id=user_id,
            message=message,
            run_at=run_at,
            channel=channel,
            status="scheduled",
            created_at=now,
            updated_at=now,
        )

        self._reminders[reminder_id] = reminder
        return reminder

    def get(self, reminder_id: str) -> Optional[Reminder]:
        return self._reminders.get(reminder_id)

    def update_status(self, reminder_id: str, status: str) -> Optional[Reminder]:
        reminder = self._reminders.get(reminder_id)
        if reminder:
            updated = reminder.model_copy(update={
                "status": status,
                "updated_at": datetime.now(timezone.utc)
            })
            self._reminders[reminder_id] = updated
            return updated
        return None

    def update_run_at(self, reminder_id: str, run_at: datetime) -> Optional[Reminder]:
        reminder = self._reminders.get(reminder_id)
        if reminder:
            updated = reminder.model_copy(update={
                "run_at": run_at,
                "updated_at": datetime.now(timezone.utc)
            })
            self._reminders[reminder_id] = updated
            return updated
        return None

    def list(
        self,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> tuple[List[Reminder], int]:
        """List reminders with pagination support.
        
        Returns:
            Tuple of (reminders list, total count)
        """
        results = list(self._reminders.values())

        if user_id:
            results = [r for r in results if r.user_id == user_id]

        if status:
            results = [r for r in results if r.status == status]

        results = sorted(results, key=lambda r: r.created_at, reverse=True)
        total = len(results)
        
        return results[offset:offset + limit], total


storage = Stroage()
