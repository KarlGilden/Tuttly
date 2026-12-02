from fastapi import FastAPI

from .core.routers import session_routes

app = FastAPI(title="Tuttly")
app.include_router(session_routes.router)
