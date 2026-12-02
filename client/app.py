import os
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import FastAPI, Header
from fastapi.responses import FileResponse, Response

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
client_dir = Path(__file__).resolve().parent


@app.get("/")
def index() -> FileResponse:
    return FileResponse(client_dir / "index.html")


@app.get("/main.js")
def script() -> FileResponse:
    return FileResponse(client_dir / "main.js")


@app.get("/config")
def config() -> dict[str, str]:
    key = os.getenv("CLERK_PUBLISHABLE_KEY", "").strip()
    return {"publishableKey": key if key.startswith(("pk_test_", "pk_live_")) else ""}


@app.get("/api/sessions")
async def check_sessions(authorization: Annotated[str | None, Header()] = None) -> Response:
    if not authorization:
        return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})

    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            response = await client.get(
                "http://127.0.0.1:8000/sessions",
                headers={"Authorization": authorization},
            )
    except httpx.RequestError:
        return Response(status_code=502)
    return Response(status_code=response.status_code)
