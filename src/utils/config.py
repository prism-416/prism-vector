from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    log_level: str = "INFO"
    enable_ai_structuring: bool = True

    chunk_size: int = 1200
    chunk_overlap: int = 200
    max_chunks: int = 150

    gemini_api_key: str
    gemini_embedding_model: str = "models/text-embedding-004"
    gemini_embedding_endpoint: str = "https://generativelanguage.googleapis.com/v1beta"
    pydantic_ai_model: str = "google-gla:gemini-2.0-flash"

    pg_host: str = "localhost"
    pg_port: int = 5432
    pg_database: str = "prism"
    pg_user: str = "postgres"
    pg_password: str = "postgres"
    pg_sslmode: str = "prefer"
    pg_dsn: str | None = None
    pgvector_table: str = "document_chunks"


settings = Settings()
