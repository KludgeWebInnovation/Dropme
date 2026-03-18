from functools import lru_cache

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "Dropship Operating System"
    database_url: str = "sqlite:///./data/dropship_os.db"
    founder_role: str = "finance_and_strategy"
    founder_hours_per_week_min: int = 5
    founder_hours_per_week_max: int = 10
    founder_budget_zar_monthly: int = 4000
    use_github_as_record: bool = True
    core_tooling: tuple[str, ...] = ("ChatGPT Plus", "Codex", "GitHub")


@lru_cache
def get_settings() -> Settings:
    return Settings()

