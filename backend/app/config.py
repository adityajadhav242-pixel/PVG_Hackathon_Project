"""Application settings and project-root path resolution."""

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    google_api_key: str = ""
    google_genai_use_vertexai: bool = False
    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    secret_key: str
    database_url: str = "sqlite:///./data/app.db"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 20
    offline_mode: bool = False
    sim_interval_seconds: int = 5
    admin_username: str = "admin"
    admin_password: str = ""
    seed_student_pin: str = "000000"
    college_code: str = "PVG"
    college_name: str = "PVG's College of Science and Commerce"

    @property
    def database_url_from_project_root(self) -> str:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            return self.database_url
        path_text = self.database_url[len(prefix) :]
        path = Path(path_text)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"{prefix}{path.as_posix()}"

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path


settings = Settings()
