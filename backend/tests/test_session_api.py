from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure
from test_detection import EmptyDetector
from test_sites import auth_header

from app.main import create_app


def test_session_and_queue_scope(actors_file):
    rows = SimpleNamespace(sort=lambda *a: rows, limit=lambda *a: rows)
    rows.to_list = AsyncMock(return_value=[{"_id": "site", "status": "REPORTED", "revision": 0}])
    sites = AsyncMock()
    from unittest.mock import Mock

    finder = Mock(return_value=rows)
    reports = SimpleNamespace(sort=lambda *a: reports, limit=lambda *a: reports)
    reports.to_list = AsyncMock(return_value=[{"result": {"site_id": "site"}}])
    store = SimpleNamespace(
        client=SimpleNamespace(close=lambda: None),
        db=SimpleNamespace(
            sites=SimpleNamespace(find=finder, find_one=sites),
            reports=SimpleNamespace(find=Mock(return_value=reports)),
        ),
    )
    with TestClient(create_app(EmptyDetector, lambda: store)) as client:
        assert client.get("/api/session").status_code == 401
        session = client.get("/api/session", headers=auth_header("d"))
        assert session.headers["Cache-Control"] == "no-store"
        assert session.json()["actor"]["role"] == "dispatcher"
        assert {item["role"] for item in session.json()["assignees"]} == {"collector", "recycler"}
        assert "token_sha256" not in session.text
        assert client.get("/api/session", headers=auth_header("a")).json()["assignees"] == []
        for role, expected in (
            ("a", {"tenant": "north", "_id": {"$in": ["site"]}}),
            ("c", {"tenant": "north", "collector_id": "collector"}),
            ("f", {"tenant": "north", "facility_id": "facility"}),
            ("d", {"tenant": "north"}),
        ):
            response = client.get("/api/work-queue", headers=auth_header(role))
            assert response.json()[0]["site_id"] == "site"
            assert response.headers["Cache-Control"] == "no-store"
            assert finder.call_args.args[0] == expected
            assert "location" not in response.text
        rows.to_list.side_effect = ConnectionFailure()
        assert client.get("/api/work-queue", headers=auth_header("c")).status_code == 503
