"""FastAPI application entrypoint for Nagrilens MP."""

from __future__ import annotations

from fastapi import FastAPI

from src.api.routes import router
from src.config import get_settings
from src.db.session import init_db
from src.governance.guardrails import enforce_shadow_mode


def create_app() -> FastAPI:
    """Create and configure the FastAPI application in strict shadow mode."""
    settings = get_settings()
    enforce_shadow_mode(settings)
    init_db()

    app = FastAPI(
        title="Nagrilens MP — CM Helpline 181 Root-Cause Intelligence",
        description=(
            "Shadow-mode grievance root-cause clustering, repeat-complaint prevention, "
            "and officer intervention tracking API."
        ),
        version=settings.model_version,
    )
    app.include_router(router)
    return app


app = create_app()
