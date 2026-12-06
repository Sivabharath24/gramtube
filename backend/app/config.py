from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "Gramtube"
    temp_dir: Path = Path("/tmp/gramtube")
    data_dir: Path = Path("./data")
    max_concurrent_downloads: int = 3
    temp_file_ttl_seconds: int = 1800  # 30 minutes
    cleanup_interval_seconds: int = 120
    rate_limit_requests: int = 40
    rate_limit_window_seconds: int = 60
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    admin_token: str = ""
    cookies_b64: str = ""
    proxy_url: str = ""
    max_download_mb: int = 0  # 0 = unlimited; set e.g. 1500 on 512 MB containers

    model_config = SettingsConfigDict(
        env_prefix="GRAMTUBE_",
        env_file=".env",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def cookies_path(self) -> Path:
        return self.data_dir / "cookies.txt"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "gramtube.db"


settings = Settings()
