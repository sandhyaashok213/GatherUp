from datetime import datetime, timezone
import re

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import Base, engine, get_db
from .exceptions import (
    CancelledEvent, DuplicateRSVP, EventFull, EventNotFound,
    GatherUpError, UnauthorizedCancellation, UserNotFound,
)
from .models import Event, EventStatus, RSVP, RSVPStatus, User
from .schemas import EventCreate, EventOut, Message, RSVPOut, UserCreate, UserOut

app = FastAPI(
    title="GatherUp Event Management API",
    version="1.0.0",
    description="Async FastAPI event management API with RSVP capacity, validation and authorization.",
)

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

@app.on_event("startup")
async def startup():
    await init_db()

@app.exception_handler(GatherUpError)
async def gatherup_exception_handler(request: Request, exc: GatherUpError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.detail},
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        item = dict(error)
        if "ctx" in item:
            item["ctx"] = {k: str(v) for k, v in item["ctx"].items()}
        errors.append(item)
    return JSONResponse(
        status_code=422,
        content={"error": "validation_error", "detail": errors},
    )

@app.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED, tags=["Users"])
async def create_user(data: UserCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(select(User).where(User.email == data.email))
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered.")
    user = User(email=data.email)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

@app.get("/users/{user_id}", response_model=UserOut, tags=["Users"])
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if not user:
        raise UserNotFound("User not found.")
    return user

async def get_event(db: AsyncSession, event_id: int) -> Event:
    event = await db.get(Event, event_id)
    if not event:
        raise EventNotFound("Event not found.")
    return event

@app.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED, tags=["Events"])
async def create_event(
    data: EventCreate,
    creator_id: int = Query(..., description="Authenticated user's ID for this assignment"),
    db: AsyncSession = Depends(get_db),
):
    creator = await db.get(User, creator_id)
    if not creator:
        raise UserNotFound("Creator user not found.")

    event = Event(
        title=data.title,
        description=data.description,
        event_date=data.event_date,
        max_attendees=data.max_attendees,
        creator_id=creator_id,
        status=EventStatus.upcoming,
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event

@app.get("/events", response_model=list[EventOut], tags=["Events"])
async def list_upcoming_events(db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    result = await db.scalars(
        select(Event)
        .where(
            Event.event_date > now,
            Event.status == EventStatus.upcoming,
        )
        .order_by(Event.event_date.asc())
    )
    return list(result.all())

@app.post(
    "/events/{event_id}/rsvp",
    response_model=RSVPOut,
    status_code=status.HTTP_201_CREATED,
    tags=["RSVP"],
)
async def rsvp_event(
    event_id: int,
    user_id: int = Query(..., description="Authenticated user's ID for this assignment"),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        raise UserNotFound("User not found.")

    event = await get_event(db, event_id)
    if event.status == EventStatus.cancelled:
        raise CancelledEvent("RSVP is not allowed for a cancelled event.")
    if event.event_date <= datetime.now(timezone.utc):
        raise GatherUpError("RSVP is not allowed after the event date.")

    existing = await db.scalar(
        select(RSVP).where(RSVP.user_id == user_id, RSVP.event_id == event_id)
    )
    if existing:
        raise DuplicateRSVP("The user has already RSVP'd to this event.")

    registered_count = await db.scalar(
        select(func.count(RSVP.id)).where(
            RSVP.event_id == event_id,
            RSVP.status == RSVPStatus.registered,
        )
    )
    if int(registered_count or 0) >= event.max_attendees:
        raise EventFull("The event has reached its maximum attendee capacity.")

    rsvp = RSVP(user_id=user_id, event_id=event_id, status=RSVPStatus.registered)
    db.add(rsvp)
    await db.commit()

    result = await db.execute(
        select(RSVP).where(RSVP.id == rsvp.id)
    )
    rsvp = result.scalar_one()
    await db.refresh(rsvp, attribute_names=["user"])
    return rsvp

@app.get("/events/{event_id}/attendees", response_model=list[RSVPOut], tags=["RSVP"])
async def list_attendees(event_id: int, db: AsyncSession = Depends(get_db)):
    await get_event(db, event_id)
    result = await db.execute(
        select(RSVP).where(
            RSVP.event_id == event_id,
            RSVP.status == RSVPStatus.registered,
        )
    )
    attendees = list(result.scalars().all())
    for attendee in attendees:
        await db.refresh(attendee, attribute_names=["user"])
    return attendees

@app.delete("/events/{event_id}", response_model=Message, tags=["Events"])
async def cancel_event(
    event_id: int,
    user_id: int = Query(..., description="Authenticated user's ID for this assignment"),
    db: AsyncSession = Depends(get_db),
):
    event = await get_event(db, event_id)
    if event.creator_id != user_id:
        raise UnauthorizedCancellation("Only the event creator can cancel this event.")
    if event.status == EventStatus.cancelled:
        return Message(message="Event is already cancelled.")

    event.status = EventStatus.cancelled
    await db.commit()
    return Message(message="Event cancelled successfully.")

@app.get("/health", tags=["System"])
async def health():
    return {"status": "ok"}
