from pydantic import Field, SecretStr

from common.config import ServiceSettings


class Settings(ServiceSettings):
    """M6 settings: the database URL is a Secret, Qdrant's address a ConfigMap value."""

    service_name: str = "kb"
    database_url: SecretStr | None = None
    ingest_token: SecretStr | None = None  # separate from internal_token: only ingestion may write
    qdrant_url: str | None = None
    qdrant_collection: str = "chunks"
    model_cache_dir: str | None = None
    model_seed_dir: str | None = (
        None  # read-only models baked into the image, copied to the cache dir
    )
    onnx_threads: int | None = Field(default=None, ge=1)  # default: the container's CPU quota
    max_body_bytes: int = 1_000_000
