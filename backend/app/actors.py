"""Per-tenant pilot credentials provisioned outside the application."""

import os
from functools import lru_cache
from hashlib import sha256
from hmac import compare_digest
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

Role = Literal["reporter", "dispatcher", "collector", "recycler", "verifier"]
IDENTIFIER = r"^[a-zA-Z0-9_-]{1,64}$"
bearer = HTTPBearer(auto_error=False)


class Actor(BaseModel):
    id: str = Field(pattern=IDENTIFIER)
    tenant: str = Field(pattern=IDENTIFIER)
    role: Role


class Credential(Actor):
    token_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


@lru_cache(maxsize=1)
def credentials() -> list[Credential]:
    path = os.environ.get("WASTE_CREDENTIALS_PATH")
    if not path:
        raise HTTPException(503, "Credentials are not configured")
    try:
        with Path(path).open("rb") as source:
            entries = source.read(1024 * 1024 + 1)
        if len(entries) > 1024 * 1024:
            raise ValueError("Credentials file too large")
        items = TypeAdapter(list[Credential]).validate_json(entries)
        if len({item.token_sha256 for item in items}) != len(items):
            raise ValueError("Duplicate credentials")
        if len({(item.tenant, item.id) for item in items}) != len(items):
            raise ValueError("Duplicate actors")
        return items
    except (OSError, ValueError, ValidationError) as error:
        raise HTTPException(503, "Unable to load credentials") from error


def signed_in(auth: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> Actor:
    if auth is None or not 32 <= len(auth.credentials) <= 512:
        raise HTTPException(401, "Bearer credentials required", headers={"WWW-Authenticate": "Bearer"})
    digest = sha256(auth.credentials.encode()).hexdigest()
    match = next((item for item in credentials() if compare_digest(item.token_sha256, digest)), None)
    if match is None:
        raise HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})
    return Actor(id=match.id, tenant=match.tenant, role=match.role)


def require_role(actor: Actor, *roles: Role) -> None:
    if actor.role not in roles:
        raise HTTPException(403, "Role cannot perform this action")
