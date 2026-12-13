"""The user's profile (profiles table, one row per Supabase Auth user).

The row is created by a database trigger when someone signs up (migration
001), so the API only reads it and updates the timezone.
"""

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, field_validator


class Profile(BaseModel):
    user_id: str
    email: str | None = None
    full_name: str | None = None
    # The daily run limit resets at midnight in this timezone.
    timezone: str = "UTC"
    created_at: datetime | None = None


class TimezoneUpdate(BaseModel):
    timezone: str

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        value = value.strip()
        if value == "UTC":
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("That timezone isn't recognised") from None
        return value