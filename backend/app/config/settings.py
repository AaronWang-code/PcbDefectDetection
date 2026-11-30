from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "PCBGuard"
    debug: bool = True
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    minio_endpoint: str = "localhost:9000"
    minio_public_endpoint: str = "localhost:9000"
    minio_access_key: str = "pcbguard"
    minio_secret_key: str
    minio_bucket: str = "pcbguard-assets"
    storage_backend: str = "minio"
    local_storage_dir: str = "storage"
    jwt_secret_key: str
    access_token_expire_minutes: int = 480
    cookie_secure: bool = False
    model_yolo11l_weights: str = "../yolov11/runs/train/yolo11L/weights/best.pt"
    model_rtdetr_weights: str = "../rt-detr/runs/train/rtdetr-AKConv/weights/best.pt"
    model_rtdetr_python: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    agent_temperature: float = 0.1
    agent_history_messages: int = 20
    agent_instructions_file: str = "AGENTS.md"
    agent_skills_dir: str = "skills"
    knowledge_dir: str = "knowledge"
    knowledge_top_k: int = 5
    knowledge_use_embeddings: bool = False
    report_output_dir: str = "../output/pdf"
    pdf_font_path: str = ""
    initial_admin_username: str = ""
    initial_admin_email: str = ""
    initial_admin_password: str = ""
    cors_origins_raw: str = "http://localhost:3000,http://localhost:5173"

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug(cls, value):
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"release", "prod", "production"}:
                return False
            if normalized in {"debug", "dev", "development"}:
                return True
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [v.strip() for v in self.cors_origins_raw.split(",") if v.strip()]

    @property
    def storage_is_local(self) -> bool:
        return self.storage_backend.lower() == "local"

    @property
    def local_storage_path(self) -> Path:
        return self.resolve_path(self.local_storage_dir)

    @staticmethod
    def resolve_path(value: str | Path) -> Path:
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return path.resolve()

    @property
    def weights_path(self) -> Path:
        return self.resolve_path(self.model_yolo11l_weights)

    @property
    def rtdetr_weights_path(self) -> Path:
        return self.resolve_path(self.model_rtdetr_weights)

    @property
    def rtdetr_python_path(self) -> Path | None:
        return self.resolve_path(self.model_rtdetr_python) if self.model_rtdetr_python else None

    @property
    def knowledge_path(self) -> Path:
        return self.resolve_path(self.knowledge_dir)

    @property
    def agent_instructions_path(self) -> Path:
        return self.resolve_path(self.agent_instructions_file)

    @property
    def agent_skills_path(self) -> Path:
        return self.resolve_path(self.agent_skills_dir)

    @property
    def report_path(self) -> Path:
        return self.resolve_path(self.report_output_dir)

    @property
    def model_roots(self) -> dict[str, Path]:
        return {
            "yolo11l": PROJECT_ROOT / "yolov11",
            "rtdetr": PROJECT_ROOT / "rt-detr",
        }

    @property
    def knowledge_path(self) -> Path:
        return Path(self.knowledge_dir).resolve()

    @property
    def agent_instructions_path(self) -> Path:
        return Path(self.agent_instructions_file).resolve()

    @property
    def agent_skills_path(self) -> Path:
        return Path(self.agent_skills_dir).resolve()

    @property
    def report_path(self) -> Path:
        return Path(self.report_output_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
