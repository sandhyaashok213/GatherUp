# GatherUp — Async FastAPI Event Management API

GatherUp is a FastAPI event management API built with **async SQLAlchemy** and SQLite.

## Features

- Async SQLAlchemy database operations
- Async FastAPI route handlers
- Event creation with `201 Created`
- Future-date validation
- Positive attendee-capacity validation
- Email regex validation
- Upcoming-event filtering
- RSVP registration
- Duplicate RSVP prevention
- Capacity management
- Attendee listing
- Creator-only event cancellation
- Cancelled-event RSVP protection
- Structured error responses
- Swagger/OpenAPI documentation at `/docs`

## Project structure

```text
GatherUp/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── exceptions.py
│   ├── main.py
│   ├── models.py
│   └── schemas.py
├── tests/
│   ├── __init__.py
│   └── test_api.py
├── requirements.txt
└── README.md
```

## Installation

Python 3.11+ recommended.

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Run

```bash
uvicorn app.main:app --reload
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

The SQLite database `gatherup.db` is created automatically.

## API flow

### 1. Create a user

```http
POST /users
```

Example:

```json
{
  "email": "student@example.com"
}
```

This returns `201 Created`.

### 2. Create an event

```http
POST /events?creator_id=1
```

Example:

```json
{
  "title": "FastAPI Meetup",
  "description": "Async API workshop",
  "event_date": "2027-01-15T18:00:00Z",
  "max_attendees": 50
}
```

The event date must be in the future and `max_attendees` must be greater than zero.

### 3. List upcoming events

```http
GET /events
```

Only events whose date is in the future and whose status is `upcoming` are returned.

### 4. RSVP

```http
POST /events/1/rsvp?user_id=2
```

A successful RSVP returns `201 Created`.

The API rejects:

- duplicate RSVP
- RSVP when capacity is full
- RSVP to cancelled events
- RSVP after the event date

### 5. View attendees

```http
GET /events/1/attendees
```

Returns registered users and their RSVP details.

### 6. Cancel an event

```http
DELETE /events/1?user_id=1
```

Only the event creator can cancel the event. Cancellation changes the event status to `cancelled`; the row is not deleted.

## Email validation

User emails are validated using a regular expression:

```python
^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$
```

Invalid addresses result in `422 Unprocessable Entity`.

## Async database

The project uses:

```python
create_async_engine(...)
async_sessionmaker(...)
AsyncSession
```

Database route operations use `async def` and `await`.

## Status codes

| Situation | Status |
|---|---:|
| Successful user creation | 201 |
| Successful event creation | 201 |
| Successful RSVP | 201 |
| Invalid event/date/email input | 422 |
| Event full | 400 |
| Duplicate RSVP | 400 |
| RSVP to cancelled event | 400 |
| Event not found | 404 |
| User not found | 404 |
| Unauthorized cancellation | 403 |

## Tests

Run:

```bash
pytest -q
```

The test suite covers event creation, future-date validation, upcoming filtering, RSVP creation, capacity, duplicate RSVP, attendee listing, creator-only cancellation, cancelled-event RSVP protection, email validation, and async database operations.

## Assignment submission

Submit only one ZIP file:

```text
StudentName_GatherUp.zip
```

Do not include `.venv`, `venv`, `__pycache__`, `.pytest_cache`, or the generated `gatherup.db`.


## Verification note

The project is configured for `aiosqlite` and async SQLAlchemy as required. The execution
environment used to prepare this ZIP did not have `aiosqlite` installed and had no network
access to install it, so the included pytest suite could not be executed here. The test suite
and all required dependency declarations are included for local execution after:

```bash
pip install -r requirements.txt
pytest -q
```
