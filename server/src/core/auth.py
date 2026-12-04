import os
from dataclasses import dataclass
from typing import Annotated

from clerk_backend_api import AuthenticateRequestOptions, authenticate_request
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


@dataclass
class BearerRequest:
    headers: dict[str, str]


def authorized_party_origins() -> list[str]:
    return [
        origin.strip()
        for origin in os.getenv("CLERK_AUTHORIZED_PARTIES", "").split(",")
        if origin.strip()
    ]


def require_provider_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    unauthorized = HTTPException(
        status_code=401,
        detail="A valid Clerk session token is required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    jwt_key = os.getenv("CLERK_JWT_KEY", "").strip().replace("\\n", "\n")
    issuer = os.getenv("CLERK_ISSUER", "").strip()
    origins = authorized_party_origins()
    if not jwt_key or not issuer or not origins:
        raise HTTPException(status_code=503, detail="Authentication is unavailable")

    state = authenticate_request(
        BearerRequest({"Authorization": f"Bearer {credentials.credentials}"}),
        AuthenticateRequestOptions(
            jwt_key=jwt_key, authorized_parties=origins, accepts_token=["session_token"]
        ),
    )
    if not state.is_signed_in or not state.payload:
        raise unauthorized

    claims = state.payload
    subject = claims.get("sub")
    session_id = claims.get("sid")
    if (
        claims.get("iss") != issuer
        or not isinstance(subject, str)
        or not subject.startswith("user_")
        or not isinstance(session_id, str)
        or not session_id.startswith("sess_")
        or not isinstance(claims.get("exp"), int)
        or claims.get("sts", "active") != "active"
    ):
        raise unauthorized

    return subject
