from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://radiology:radiology@localhost:5432/radiology_db"

    # Auth
    jwt_secret: str = "change-me-to-a-secure-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # Storage
    storage_backend: str = "local"
    storage_path: str = "./data/images"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None

    # AI Providers
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma4"

    # Provider Routing
    default_provider: str = "ollama"
    urgent_provider: str = "openai"
    routine_provider: str = "ollama"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # Notifications
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    notification_from_email: str = "radiology-ai@hospital.local"

    # FHIR
    fhir_server_url: str | None = None
    fhir_auth_token: str | None = None

    # Application
    app_name: str = "Radiology AI"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = True
    log_level: str = "INFO"


settings = Settings()
