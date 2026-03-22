from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from app.api import router
from app.config import get_settings
from app.database import create_db_and_tables, engine
from app.seed import seed_reference_data
from app.web import build_web_router

settings = get_settings()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def create_app(*, run_startup: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if run_startup:
            create_db_and_tables()
            with Session(engine) as session:
                seed_reference_data(session, mode=settings.seed_mode)
        yield

    app = FastAPI(
        title=settings.app_name,
        summary="Lightweight dropshipping control tower for strategy, execution, and evidence-based approvals.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(router)
    app.include_router(build_web_router(templates, settings))
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/dashboard", status_code=302)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
