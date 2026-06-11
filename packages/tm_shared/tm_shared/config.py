"""共享配置模型。"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用运行配置。"""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    tm_env: str = Field(default="development", alias="TM_ENV")
    tm_api_host: str = Field(default="0.0.0.0", alias="TM_API_HOST")
    tm_api_port: int = Field(default=8000, alias="TM_API_PORT")
    tm_api_cors_origins: str = Field(default="http://localhost:3000", alias="TM_API_CORS_ORIGINS")
    public_base_url: str = Field(default="http://localhost:3000", alias="TM_PUBLIC_BASE_URL")
    tm_allowed_hosts: str = Field(default="localhost,127.0.0.1", alias="TM_ALLOWED_HOSTS")
    log_level: str = Field(default="INFO", alias="TM_LOG_LEVEL")
    backup_dir: str = Field(default="./backups", alias="TM_BACKUP_DIR")
    backup_retention_days: int = Field(default=14, alias="TM_BACKUP_RETENTION_DAYS")
    require_production_secrets: bool = Field(default=False, alias="TM_REQUIRE_PRODUCTION_SECRETS")

    database_url: str = Field(
        default="postgresql+psycopg://tm_web:tm_web_dev_password@localhost:5432/tm_web",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    celery_broker_url: str = Field(default="redis://localhost:6379/1", alias="CELERY_BROKER_URL")
    celery_result_backend: str = Field(
        default="redis://localhost:6379/2",
        alias="CELERY_RESULT_BACKEND",
    )
    redis_key_prefix: str = Field(default="tm:web:dev", alias="TM_REDIS_KEY_PREFIX")

    s3_endpoint_url: str = Field(default="http://localhost:9000", alias="S3_ENDPOINT_URL")
    s3_access_key_id: str = Field(default="tmwebminio", alias="S3_ACCESS_KEY_ID")
    s3_secret_access_key: str = Field(default="tmwebminiosecret", alias="S3_SECRET_ACCESS_KEY")
    s3_bucket: str = Field(default="tm-web-dev", alias="S3_BUCKET")
    s3_region: str = Field(default="us-east-1", alias="S3_REGION")

    @property
    def cors_origins(self) -> list[str]:
        """把逗号分隔的 CORS 配置转成列表。"""

        return [origin.strip() for origin in self.tm_api_cors_origins.split(",") if origin.strip()]

    @property
    def allowed_hosts(self) -> list[str]:
        """把逗号分隔的 Host 配置转成列表。"""

        return [host.strip() for host in self.tm_allowed_hosts.split(",") if host.strip()]


@lru_cache
def get_settings() -> Settings:
    """返回带缓存的运行配置。"""

    return Settings()
