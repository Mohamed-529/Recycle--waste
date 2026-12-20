import json
from hashlib import sha256

import pytest

from app.actors import credentials


@pytest.fixture
def actors_file(monkeypatch, tmp_path):
    file = tmp_path / "actors.json"
    entries = [
        {
            "id": identity,
            "tenant": tenant,
            "role": role,
            "token_sha256": sha256((seed * 32).encode()).hexdigest(),
        }
        for seed, identity, tenant, role in [
            ("a", "resident", "north", "reporter"),
            ("b", "resident", "south", "reporter"),
            ("d", "dispatcher", "north", "dispatcher"),
            ("c", "collector", "north", "collector"),
            ("e", "other-collector", "north", "collector"),
            ("f", "facility", "north", "recycler"),
            ("v", "verifier", "north", "verifier"),
        ]
    ]
    file.write_text(json.dumps(entries))
    monkeypatch.setenv("WASTE_CREDENTIALS_PATH", str(file))
    credentials.cache_clear()
    yield file
    credentials.cache_clear()
