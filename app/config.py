import os
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str
    database_url: str
    founder_role: str
    founder_hours_per_week_min: int
    founder_hours_per_week_max: int
    founder_budget_zar_monthly: int
    use_github_as_record: bool
    core_tooling: tuple[str, ...]
    github_owner: str | None = None
    github_repo: str | None = None
    github_token: str | None = None
    github_branch: str = "main"
    private_app_url: str | None = None
    seed_mode: Literal["demo", "empty"] = "demo"
    fetch_timeout_seconds: int = 10
    fetch_user_agent: str = "dropship-os/1.0"

    @property
    def github_sync_configured(self) -> bool:
        return bool(self.github_owner and self.github_repo and self.github_token)


@lru_cache
def get_settings() -> Settings:
    return Settings(
        app_name=os.getenv("APP_NAME", "Dropship Operating System"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./data/dropship_os.db"),
        founder_role=os.getenv("FOUNDER_ROLE", "finance_and_strategy"),
        founder_hours_per_week_min=int(os.getenv("FOUNDER_HOURS_PER_WEEK_MIN", "5")),
        founder_hours_per_week_max=int(os.getenv("FOUNDER_HOURS_PER_WEEK_MAX", "10")),
        founder_budget_zar_monthly=int(os.getenv("FOUNDER_BUDGET_ZAR_MONTHLY", "4000")),
        use_github_as_record=os.getenv("USE_GITHUB_AS_RECORD", "true").lower() in {"1", "true", "yes"},
        core_tooling=("ChatGPT Plus", "Codex", "GitHub"),
        github_owner=os.getenv("GITHUB_OWNER"),
        github_repo=os.getenv("GITHUB_REPO"),
        github_token=os.getenv("GITHUB_TOKEN"),
        github_branch=os.getenv("GITHUB_BRANCH", "main"),
        private_app_url=os.getenv("PRIVATE_APP_URL"),
        seed_mode=os.getenv("SEED_MODE", "demo"),
        fetch_timeout_seconds=int(os.getenv("FETCH_TIMEOUT_SECONDS", "10")),
        fetch_user_agent=os.getenv("FETCH_USER_AGENT", "dropship-os/1.0"),
    )
