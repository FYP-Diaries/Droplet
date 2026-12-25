from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, connectors, events, execution, node_types, templates, workflows
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.services.engine import app_triggers, schedules


@asynccontextmanager
async def lifespan(_app: FastAPI):
    schedules.start_scheduler()  # runs scheduled workflows (D-18)
    app_triggers.start_checker()  # watches apps for new emails, rows and events
    yield
    app_triggers.stop_checker()
    schedules.stop_scheduler()


app = FastAPI(title="Droplet Workflow Engine API", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

app.include_router(auth.router)
app.include_router(workflows.router)
app.include_router(templates.router)
app.include_router(execution.router)
app.include_router(execution.limits_router)
app.include_router(node_types.router)
app.include_router(connectors.router)
app.include_router(events.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "droplet-engine"}