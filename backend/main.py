from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from catalog import load_catalog
from routers import v1_catalog


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.catalog = load_catalog()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Bubble Tea Public API",
    description="A public, read-only educational API for exploring the Bubble Tea catalog.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(v1_catalog.router)


@app.get("/", tags=["Root"])
def root() -> dict[str, str]:
    return {"name": app.title, "version": app.version, "docs": "/docs"}
