from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.shared.config import Settings


async def test_health_returns_ok() -> None:
    app = create_app(Settings(app_env="test"))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
