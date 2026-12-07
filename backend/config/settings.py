from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'duco_agent.db'}"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    tts_provider: str = "local"
    elevenlabs_api_key: str = ""

    mock_policy_config_path: str = str(BASE_DIR / "backend" / "config" / "policies.json")
    medical_codes_path: str = str(BASE_DIR / "backend" / "config" / "medical_codes.json")

    uploads_dir: str = str(BASE_DIR / "uploads")
    reports_dir: str = str(BASE_DIR / "generated_reports")
    audio_dir: str = str(BASE_DIR / "generated_audio")

    max_upload_size_mb: int = 15
    workflow_max_retries: int = 2

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
