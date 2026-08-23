from datetime import datetime, timedelta, timezone
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

@pytest.fixture
async def client():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await engine.dispose()

async def create_user(client, email):
    response = await client.post("/users", json={"email": email})
    assert response.status_code == 201
    return response.json()

async def create_event(client, user_id, days=2):
    date = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    response = await client.post(
        f"/events?creator_id={user_id}",
        json={
            "title": "Python Meetup",
            "description": "Async FastAPI event",
            "event_date": date,
            "max_attendees": 2,
        },
    )
    return response

@pytest.mark.anyio
async def test_event_creation_and_future_validation(client):
    user = await create_user(client, "creator@example.com")
    response = await create_event(client, user["id"])
    assert response.status_code == 201

    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    response = await client.post(
        f"/events?creator_id={user['id']}",
        json={
            "title": "Past",
            "description": "Invalid",
            "event_date": past,
            "max_attendees": 2,
        },
    )
    assert response.status_code == 422

@pytest.mark.anyio
async def test_upcoming_listing_and_cancellation(client):
    creator = await create_user(client, "creator@example.com")
    event = (await create_event(client, creator["id"])).json()

    listing = await client.get("/events")
    assert listing.status_code == 200
    assert any(x["id"] == event["id"] for x in listing.json())

    cancelled = await client.delete(f"/events/{event['id']}?user_id={creator['id']}")
    assert cancelled.status_code == 200

    listing = await client.get("/events")
    assert not any(x["id"] == event["id"] for x in listing.json())

@pytest.mark.anyio
async def test_rsvp_duplicate_and_capacity(client):
    creator = await create_user(client, "creator@example.com")
    user1 = await create_user(client, "one@example.com")
    user2 = await create_user(client, "two@example.com")
    user3 = await create_user(client, "three@example.com")
    event = (await create_event(client, creator["id"])).json()

    assert (await client.post(f"/events/{event['id']}/rsvp?user_id={user1['id']}")).status_code == 201
    assert (await client.post(f"/events/{event['id']}/rsvp?user_id={user1['id']}")).status_code == 400
    assert (await client.post(f"/events/{event['id']}/rsvp?user_id={user2['id']}")).status_code == 201
    assert (await client.post(f"/events/{event['id']}/rsvp?user_id={user3['id']}")).status_code == 400

@pytest.mark.anyio
async def test_attendees_and_creator_authorization(client):
    creator = await create_user(client, "creator@example.com")
    attendee = await create_user(client, "attendee@example.com")
    other = await create_user(client, "other@example.com")
    event = (await create_event(client, creator["id"])).json()

    await client.post(f"/events/{event['id']}/rsvp?user_id={attendee['id']}")
    attendees = await client.get(f"/events/{event['id']}/attendees")
    assert attendees.status_code == 200
    assert attendees.json()[0]["user"]["email"] == attendee["email"]

    forbidden = await client.delete(f"/events/{event['id']}?user_id={other['id']}")
    assert forbidden.status_code == 403

@pytest.mark.anyio
async def test_cancelled_event_rejects_rsvp(client):
    creator = await create_user(client, "creator@example.com")
    attendee = await create_user(client, "attendee@example.com")
    event = (await create_event(client, creator["id"])).json()

    await client.delete(f"/events/{event['id']}?user_id={creator['id']}")
    response = await client.post(f"/events/{event['id']}/rsvp?user_id={attendee['id']}")
    assert response.status_code == 400

@pytest.mark.anyio
async def test_invalid_email(client):
    response = await client.post("/users", json={"email": "not-an-email"})
    assert response.status_code == 422
