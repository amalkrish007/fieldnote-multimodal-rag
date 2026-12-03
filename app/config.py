from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    log_level: str = "INFO"

    # Vector store
    qdrant_mode: str = "local"  # local | server | memory
    qdrant_path: str = "./data/qdrant"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "fieldnote_chunks"

    # Embeddings
    text_embedding_model: str = "BAAI/bge-small-en-v1.5"
    image_embedding_model: str = "google/siglip-base-patch16-224"
    embedding_dim: int = 384

    # Chunking (~500 tokens with overlap)
    chunk_size_tokens: int = 500
    chunk_overlap_tokens: int = 50

    # Retrieval
    top_k: int = 5
    rerank_top_n: int = 5
    min_retrieval_score: float = 0.25

    # LLM via LiteLLM (optional in local/dev)
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_small_model: str = "gpt-4o-mini"
    llm_large_model: str = "gpt-4o"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 800

    # Paths
    project_root: Path = Path(__file__).resolve().parents[1]
    upload_dir: str = "./data/uploads"
    documents_registry_path: str = "./data/processed/documents.json"
    corpus_version: str = "v1"
    dataset_version: str = "eval-v1"
    prompt_version: str = "grounded-v1"

    # Evaluation / pricing (null-safe; do not invent when unknown)
    eval_judge_model: str = ""
    llm_input_cost_per_1k: float | None = None
    llm_output_cost_per_1k: float | None = None

    # Relational database (Phase 3 Step 1)
    # Prefer PostgreSQL in development/production. SQLite is supported for tests.
    database_url: str = "postgresql+psycopg://fieldnote:fieldnote@localhost:5432/fieldnote"

    # Authentication / JWT (Phase 3 Step 2)
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Allow insecure/missing JWT secret only for automated tests.
    allow_insecure_jwt: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def require_jwt_secret(self) -> str:
        """Return a validated JWT signing secret.

        Raises RuntimeError when configuration is insecure outside tests.
        """
        secret = (self.jwt_secret or "").strip()
        if self.app_env.lower() in {"test", "testing"} or self.allow_insecure_jwt:
            if not secret:
                return "test-only-insecure-jwt-secret-do-not-use"
            return secret
        if not secret or len(secret) < 32:
            raise RuntimeError(
                "JWT_SECRET must be set to a strong value (at least 32 characters) "
                "for non-test environments."
            )
        if secret in {"changeme", "secret", "password", "jwt_secret"}:
            raise RuntimeError("JWT_SECRET is insecure; choose a unique strong secret.")
        return secret

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        if not path.is_absolute():
            path = self.project_root / path
        return path

    @property
    def registry_path(self) -> Path:
        path = Path(self.documents_registry_path)
        if not path.is_absolute():
            path = self.project_root / path
        return path

    @property
    def qdrant_storage_path(self) -> Path:
        path = Path(self.qdrant_path)
        if not path.is_absolute():
            path = self.project_root / path
        return path


settings = Settings()
