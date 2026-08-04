import pytest
from httpx import ASGITransport, AsyncClient

from app.db.database import get_db
from app.main import app


class FakeSession:
    async def scalar(self, *args, **kwargs):
        return 0

    async def execute(self, *args, **kwargs):
        class FakeResult:
            def scalars(self):
                class FakeScalars:
                    def all(self):
                        return []

                return FakeScalars()

        return FakeResult()


async def override_get_db():
    yield FakeSession()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")

    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_generate_replies_requires_auth(client):
    response = await client.post(
        "/replies/generate",
        json={
            "thread_id": "thread_test",
            "tone": "professional",
            "length": "medium",
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_thread_context_requires_auth(client):
    response = await client.get("/threads/thread_test_123")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_metrics_dashboard(client):
    response = await client.get("/metrics/dashboard")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["data"]["ai_generations_total"] == 0
    assert data["data"]["safety_flags_total"] == 0
    assert data["data"]["drafts_created_total"] == 0
    assert data["data"]["style_profiles_updated_total"] == 0
