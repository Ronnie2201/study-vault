import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db
from app.main import create_application


@pytest.fixture
def app(test_db):
    """Create a fresh app instance for each test"""
    application = create_application()

    def override_get_db():
        yield test_db

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.mark.asyncio
async def test_health_endpoint(app):
    """Test that the health endpoint returns 200 OK."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "database" in data
        assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_health_endpoint_reports_unavailable_database():
    application = create_application()

    class UnavailableDatabase:
        def execute(self, _statement):
            raise SQLAlchemyError("database unavailable")

    def override_get_db():
        yield UnavailableDatabase()

    application.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database unavailable"


@pytest.mark.asyncio
async def test_metrics_endpoint_is_available():
    application = create_application()
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
