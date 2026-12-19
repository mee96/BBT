from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from catalog import load_catalog
from routers import bbt, categorias, toppings, v1_catalog


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.catalog = load_catalog()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="🧋 BubbleTea API",
    description="API de gestió de begudes bubble tea",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Catàleg públic (lectura lliure)
app.include_router(bbt.router)
app.include_router(categorias.router)
app.include_router(toppings.router)
app.include_router(v1_catalog.router)

# M0 · Containment (#4, #5, #6): users and orders routers removed.
# The catalog is read-only: no write routes are registered.

@app.get("/", tags=["Root"])
def root() -> dict[str, object]:
    return {
        "mensaje": "🧋 Bienvenido a la BubbleTea API",
        "version": "1.0.0",
        "docs": "/docs",
    }