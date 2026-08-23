from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .models import EventStatus, RSVPStatus

EMAIL_REGEX = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

class UserCreate(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        import re
        if not re.fullmatch(EMAIL_REGEX, value):
            raise ValueError("Invalid email address.")
        return value.lower()

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str

class EventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1, max_length=1000)
    event_date: datetime
    max_attendees: int = Field(..., gt=0)

    @field_validator("title", "description")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value must not be blank.")
        return value.strip()

    @field_validator("event_date")
    @classmethod
    def future_date(cls, value: datetime) -> datetime:
        now = datetime.now(timezone.utc)
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        if value <= now:
            raise ValueError("event_date must be in the future.")
        return value

class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    event_date: datetime
    max_attendees: int
    creator_id: int
    status: EventStatus

class RSVPOut(BaseModel):
    id: int
    user_id: int
    event_id: int
    status: RSVPStatus
    user: UserOut

class Message(BaseModel):
    message: str
