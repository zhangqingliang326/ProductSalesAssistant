"""
Configuration - All settings in one place.
User-configurable settings are stored in data/user_config.json and override defaults.
Supports hot-reload: settings are reloaded from user_config.json on each access.
"""
from pydantic_settings import BaseSettings
from pathlib import Path
import json
import time


class Settings(BaseSettings):
    # === LLM Configuration ===
    llm_api_url: str = "https://api.stepfun.com/step_plan/v1"
    llm_api_key: str = ""
    llm_model: str = "step-3.7-flash"
    llm_embedding_model: str = ""

    # === Server ===
    host: str = "0.0.0.0"
    port: int = 8000

    # === Paths ===
    base_dir: Path = Path(__file__).resolve().parent.parent
    data_dir: Path = base_dir / "data"
    chroma_dir: Path = data_dir / "chroma"
    uploads_dir: Path = data_dir / "uploads"

    # === Knowledge Base ===
    collection_name: str = "product_knowledge"
    chunk_size: int = 500
    chunk_overlap: int = 50

    # === AI ===
    max_context_chunks: int = 5
    chat_max_tokens: int = 2048
    recommend_max_tokens: int = 1024

    model_config = {
        "env_file": str(base_dir / ".env"),
    }


def _load_user_config() -> Settings:
    """Override defaults with user config from data/user_config.json"""
    settings = Settings()
    config_file = settings.data_dir / "user_config.json"
    if config_file.exists():
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                user_data = json.load(f)
            for key, value in user_data.items():
                if hasattr(settings, key):
                    setattr(settings, key, value)
        except Exception:
            pass
    return settings


settings = _load_user_config()

# Hot-reload: track last mtime, reload when file changes
_config_file = settings.data_dir / "user_config.json"
_last_config_mtime = _config_file.stat().st_mtime if _config_file.exists() else 0


def reload_settings():
    """Reload settings from user_config.json if file has changed"""
    global settings, _last_config_mtime
    if _config_file.exists():
        try:
            mtime = _config_file.stat().st_mtime
            if mtime > _last_config_mtime:
                settings = _load_user_config()
                _last_config_mtime = mtime
        except Exception:
            pass


# Ensure directories exist
settings.chroma_dir.mkdir(parents=True, exist_ok=True)
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
