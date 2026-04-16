from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database import Base, engine
from app.routers import datasets, elements


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Create all tables on startup if they don't exist.
    In a production environment this would be replaced by Alembic migrations
    (see alembic/ directory), but this keeps local dev and test setup zero-config.
    """
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## Data Structure Management Service

A REST API that acts as a **metadata catalog** — it tracks *what* data you store,
not the data itself.

### Core concepts

| Resource | Description |
|---|---|
| **Dataset** | A named business entity (e.g. `Customer`, `Order`) |
| **Data Element** | A single attribute within a dataset (e.g. `email`, `date_of_birth`) |

### Key features
- Create and manage datasets with unique names
- Define typed data elements (`string`, `integer`, `email`, `date`, …)
- Mark elements as **PII** for compliance visibility
- Set **retention policies** per element
- Filter and search elements by type, PII flag, or name
- Full OpenAPI documentation
""",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(datasets.router)
app.include_router(elements.router)


@app.get("/health", tags=["Health"], summary="Health check")
def health_check():
    return {"status": "healthy", "version": settings.APP_VERSION}
