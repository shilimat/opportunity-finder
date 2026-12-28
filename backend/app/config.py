from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OF_", env_file=BACKEND_DIR.parent / ".env", extra="ignore")

    db_path: Path = BACKEND_DIR / "data" / "finder.db"
    ai_model: str = "claude-opus-5-6"
    public_url: str = "http://localhost:5173"  # where people open the app
    google_client_id: str = ""
    google_client_secret: str = ""

    @property
    def accounts_path(self) -> Path:
        return self.db_path.parent / "accounts.db"


settings = Settings()
