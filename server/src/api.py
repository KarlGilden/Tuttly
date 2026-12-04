from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.auth import authorized_party_origins

from .core.routers import chat_routes, review_routes, session_routes

app = FastAPI(title="Tuttly")
app.add_middleware(
    CORSMiddleware,
    allow_origins=authorized_party_origins(),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(session_routes.router)
app.include_router(review_routes.router)
app.include_router(chat_routes.router)
