from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure
from test_detection import EmptyDetector

from app.main import create_app
from app.vision import DetectorUnavailable


def test_readiness_reports_dependency_state():
    hello = AsyncMock(return_value={"setName": "fixture", "isWritablePrimary": True})
    initialize = AsyncMock()
    store = SimpleNamespace(
        client=SimpleNamespace(close=lambda: None, admin=SimpleNamespace(command=hello)),
        initialize=initialize,
    )
    with TestClient(create_app(EmptyDetector, lambda: store)) as client:
        assert client.get("/readyz").json() == {"status": "ready"}
        initialize.assert_awaited_once()
        hello.return_value = {"setName": "fixture", "isWritablePrimary": False}
        assert client.get("/readyz").status_code == 503
        hello.side_effect = ConnectionFailure()
        assert client.get("/readyz").status_code == 503

    def missing():
        raise DetectorUnavailable("fixture")

    with TestClient(create_app(missing, lambda: store)) as client:
        assert client.get("/readyz").json()["detail"] == "Vision model unavailable"
    with TestClient(create_app(EmptyDetector, lambda: None)) as client:
        assert client.get("/readyz").status_code == 503
