"""Application configuration for MAPC."""
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field

class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    database_path: Path = Field(default=Path("mapc.db"), alias="db_path")
    role: str = "AGENT"
    max_page_size: int = Field(default=25, ge=1, le=100)
    idempotency_ttl_days: int = Field(default=30, ge=1)
    lease_seconds: int = Field(default=1800, ge=1)

    @classmethod
    def from_file(cls, path: str | Path) -> "Settings":
        import json
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.model_validate(data)

    @property
    def db_path(self) -> Path:
        return self.database_path

Config = Settings
