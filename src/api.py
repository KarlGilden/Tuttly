from fastapi import FastAPI

from .core.routers import chat_routes, review_routes, session_routes

app = FastAPI(title="Tuttly")
app.include_router(session_routes.router)
app.include_router(review_routes.router)
app.include_router(chat_routes.router)
