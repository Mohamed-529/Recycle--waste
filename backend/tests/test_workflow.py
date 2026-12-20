from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure
from test_detection import EmptyDetector
from test_sites import auth_header

from app import workflow_api
from app.actors import Actor
from app.main import create_app
from app.workflow import StatusChange, WorkflowError, WorkflowResult, decide

SITE = {
    "status": "ASSIGNED",
    "collector_id": "collector",
    "facility_id": "facility",
    "revision": 2,
    "location": {"type": "Point", "coordinates": [1, 1]},
}
ROSTER = {"collector": "collector", "facility": "recycler"}


@pytest.mark.parametrize(
    ("actor_id", "role", "before", "target", "options", "expected"),
    [
        ("collector", "collector", "ASSIGNED", "ACCEPTED", {}, "ACCEPTED"),
        ("other", "collector", "ASSIGNED", "ACCEPTED", {}, 403),
        (
            "dispatcher",
            "dispatcher",
            "TRIAGED",
            "ASSIGNED",
            {"collector_id": "collector", "facility_id": "facility"},
            "ASSIGNED",
        ),
        (
            "dispatcher",
            "dispatcher",
            "TRIAGED",
            "ASSIGNED",
            {"collector_id": "foreign", "facility_id": "facility"},
            422,
        ),
        ("dispatcher", "dispatcher", "TRIAGED", "ASSIGNED", {}, 422),
        ("dispatcher", "dispatcher", "REPORTED", "TRIAGED", {}, "TRIAGED"),
        ("dispatcher", "dispatcher", "REPORTED", "TRIAGED", {"collector_id": "collector"}, 422),
        ("dispatcher", "dispatcher", "REPORTED", "CANCELLED", {}, 409),
        ("reporter", "reporter", "REPORTED", "TRIAGED", {}, 403),
        ("collector", "collector", "IN_TRANSIT", "DISPUTED", {}, "DISPUTED"),
        ("dispatcher", "dispatcher", "DELIVERED", "VERIFIED", {}, 409),
    ],
)
def test_workflow_transition(actor_id, role, before, target, options, expected):
    actor = Actor(id=actor_id, tenant="north", role=role)
    status = StatusChange(status=target, revision=2, reason="test case", **options)
    if isinstance(expected, int):
        with pytest.raises(WorkflowError) as raised:
            decide({**SITE, "status": before}, actor, status, ROSTER)
        assert raised.value.status == expected
    else:
        assert decide({**SITE, "status": before}, actor, status, ROSTER)["status"] == expected


def test_workflow_routes(actors_file, monkeypatch):
    find = AsyncMock(return_value=SITE)
    database = SimpleNamespace(sites=SimpleNamespace(find_one=find))
    store = SimpleNamespace(db=database, client=SimpleNamespace(close=lambda: None))

    async def mutate(store, actor, site_id, key, operation, revision, payload, reason, apply):
        if key == "conflict":
            raise WorkflowError(409, "stale")
        if key == "outage":
            raise ConnectionFailure()
        fields = await apply(SITE, None)
        return WorkflowResult(
            site_id=site_id,
            revision=revision + 1,
            collector_id="collector",
            facility_id="facility",
            status=fields["status"],
        )

    monkeypatch.setattr(workflow_api, "mutate_site", mutate)
    with TestClient(create_app(EmptyDetector, lambda: store)) as client:
        route = "/api/sites/s1/status"
        body = {"status": "ACCEPTED", "revision": 2, "reason": "accept offer"}
        assert (
            client.patch(route, headers={**auth_header("c"), "Idempotency-Key": "a"}, json=body).json()[
                "revision"
            ]
            == 3
        )
        assert (
            client.patch(
                route, headers={**auth_header("c"), "Idempotency-Key": "conflict"}, json=body
            ).status_code
            == 409
        )
        assert (
            client.patch(
                route, headers={**auth_header("c"), "Idempotency-Key": "outage"}, json=body
            ).status_code
            == 503
        )
        get = "/api/sites/s1/assignment"
        assert client.get(get, headers=auth_header("c")).json()["location"]["coordinates"] == [1, 1]
        assert client.get(get, headers=auth_header("e")).status_code == 404
        find.return_value = None
        assert client.get(get, headers=auth_header("c")).status_code == 404
        find.side_effect = ConnectionFailure()
        assert client.get(get, headers=auth_header("c")).status_code == 503


@pytest.mark.asyncio
async def test_atomic_update_protocol_and_replay():
    from contextlib import asynccontextmanager

    from pymongo.errors import DuplicateKeyError

    from app.workflow_store import mutate_site

    @asynccontextmanager
    async def session_scope():
        yield session

    async def transaction(apply, **options):
        assert options["read_concern"].level == "snapshot"
        return await apply(session)

    session = SimpleNamespace(with_transaction=transaction)
    sites = SimpleNamespace(
        find_one=AsyncMock(return_value=SITE),
        update_one=AsyncMock(return_value=SimpleNamespace(modified_count=1)),
    )
    events = SimpleNamespace(find_one=AsyncMock(return_value=None), insert_one=AsyncMock())
    store = SimpleNamespace(
        db=SimpleNamespace(sites=sites, workflow_events=events),
        client=SimpleNamespace(start_session=AsyncMock(side_effect=session_scope)),
    )
    actor = Actor(id="collector", tenant="north", role="collector")
    mutation = AsyncMock(return_value={"status": "ACCEPTED"})

    async def change(revision=2, payload=None):
        return await mutate_site(
            store,
            actor,
            "site",
            "key",
            "status",
            revision,
            payload or {"status": "ACCEPTED"},
            "accepted",
            mutation,
        )

    assert (await change()).revision == 3
    event = events.insert_one.call_args.args[0]
    assert event["actor_id"] == "collector"
    assert sites.update_one.call_args.args[0] == {"_id": "site", "tenant": "north", "revision": 2}
    events.find_one.return_value = event
    assert (await change()).revision == 3
    with pytest.raises(WorkflowError, match="Idempotency"):
        await change(payload={"status": "IN_TRANSIT"})
    events.find_one.return_value = None
    with pytest.raises(WorkflowError, match="stale"):
        await change(revision=1)
    sites.update_one.return_value = SimpleNamespace(modified_count=0)
    with pytest.raises(WorkflowError, match="stale"):
        await change()
    sites.find_one.return_value = None
    with pytest.raises(WorkflowError, match="not found"):
        await change()
    sites.find_one.return_value = SITE
    sites.update_one.return_value = SimpleNamespace(modified_count=1)
    events.insert_one.side_effect = DuplicateKeyError("duplicate")
    events.find_one.side_effect = [None, event, None, None]
    assert (await change()).revision == 3
    with pytest.raises(WorkflowError, match="already exists"):
        await change()
