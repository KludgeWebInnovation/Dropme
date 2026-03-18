from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from app.api import router
from app.config import get_settings
from app.control_tower import build_control_tower_snapshot
from app.database import create_db_and_tables, engine, get_session
from app.seed import seed_reference_data

settings = get_settings()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
SessionDep = Annotated[Session, Depends(get_session)]


def create_app(*, run_startup: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if run_startup:
            create_db_and_tables()
            with Session(engine) as session:
                seed_reference_data(session)
        yield

    app = FastAPI(
        title=settings.app_name,
        summary="Lightweight dropshipping control tower for strategy, execution, and evidence-based approvals.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(router)
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/dashboard", status_code=302)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard(request: Request, session: SessionDep):
        summary = build_control_tower_snapshot(session)
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "request": request,
                "summary": summary,
                "settings": settings,
            },
        )

    return app
