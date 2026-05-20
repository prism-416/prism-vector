from __future__ import annotations

from functools import cached_property

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    log_level: str = "INFO"

    prism_api_base_url: str = "https://api.prizmatic.app/dev"
    prism_api_token: str | None = None
    prism_api_timeout_seconds: float = 30
    prism_api_max_retries: int = 2

    gemini_api_key: str | None = None
    google_api_key: str | None = None
    gemini_api_base_url: str | None = None
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 1536
    embedding_batch_size: int = 96
    embedding_include_dimensions: bool = True
    embedding_timeout_seconds: float = 60

    chunk_size: int = 4000
    chunk_overlap: int = 400
    max_chunks: int = 500
    chunk_tokenizer_model: str = "cl100k_base"

    claim_project_id: str | None = None
    claim_job_types: str = "document,work_item"
    claim_limit: int = 10

    oci_object_storage_namespace: str | None = None
    oci_object_storage_bucket: str | None = None
    oci_use_resource_principal: bool = True
    oci_config_file: str | None = None
    oci_config_profile: str = "DEFAULT"

    @cached_property
    def resolved_embedding_api_key(self) -> str:
        api_key = self.gemini_api_key or self.google_api_key
        if not api_key:
            raise RuntimeError("Set GEMINI_API_KEY or GOOGLE_API_KEY")
        return api_key

    @cached_property
    def claim_job_type_list(self) -> list[str]:
        return [item.strip() for item in self.claim_job_types.split(",") if item.strip()]

    @field_validator("embedding_model", "chunk_tokenizer_model")
    @classmethod
    def reject_provider_prefixed_model_names(cls, value: str) -> str:
        if ":" in value or value.startswith("models/"):
            raise ValueError("Use the bare model name, for example gemini-embedding-001")
        return value


settings = Settings()
