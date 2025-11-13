from pydantic import BaseModel, Field, field_validator
from datetime import datetime, timezone
from typing import Literal, List


class ReminderCreate(BaseModel):
    user_id: str = Field(min_length=1)
    message: str = Field(min_length=1, max_length=280)
    run_at: datetime
    channel: Literal["log", "file"]

    @field_validator("run_at")
    @classmethod
    def future(cls, v: datetime) -> datetime:
        now = datetime.now(timezone.utc)
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)

        if v <= now:
            raise ValueError("run_at must be in the future")

        min_future = now.timestamp() + 60
        if v.timestamp() < min_future:
            raise ValueError("run_at must be at least 1 minute in the future")

        return v


class Reminder(BaseModel):
    id: str
    user_id: str
    message: str
    run_at: datetime
    channel: Literal["log", "file"]
    status: Literal["scheduled", "sent", "canceled", "failed"]
    created_at: datetime
    updated_at: datetime


class ReminderReschedule(BaseModel):
    run_at: datetime

    @field_validator("run_at")
    @classmethod
    def future(cls, v: datetime) -> datetime:
        now = datetime.now(timezone.utc)
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)

        if v <= now:
            raise ValueError("run_at must be in the future")

        min_future = now.timestamp() + 60
        if v.timestamp() < min_future:
            raise ValueError("run_at must be at least 1 minute in the future")

        return v


class ReminderListResponse(BaseModel):
    reminders: List[Reminder]
    total: int
    limit: int
    offset: int
