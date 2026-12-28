import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OF_", env_file=ENV_FILE, extra="ignore")

    db_path: Path = BACKEND_DIR / "data" / "finder.db"
    ai_model: str = "claude-opus-5-6"
    public_url: str = "http://localhost:5173"  # where people open the app
    google_client_id: str = ""
    google_client_secret: str = ""

    @property
    def accounts_path(self) -> Path:
        return self.db_path.parent / "accounts.db"


def share_api_key(env_file: Path) -> None:
    """The Claude client only looks at real environment variables, so pass on the key from .env."""
    key = dotenv_values(env_file).get("ANTHROPIC_API_KEY")
    if key and not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = key


settings = Settings()
share_api_key(ENV_FILE)
