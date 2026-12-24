"""Settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Any OpenAI-compatible API works. The defaults point at a local Ollama server,
    # which needs no key.
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = "llama3.2:3b"
    llm_timeout_seconds: float = 120
    # Zero, because choosing a tool should not be random. Only sent to a local LLM, because
    # some hosted models reject the setting.
    llm_temperature: float = 0

    pdf_dir: Path = Path("generated-pdfs")
    # The only folder the generic agent may work in.
    workspace_dir: Path = Path("workspace")

    @property
    def is_local_llm(self) -> bool:
        return urlsplit(self.llm_base_url).hostname in LOCAL_HOSTS

    @property
    def is_key_missing(self) -> bool:
        """A hosted LLM needs a real key, not the placeholder from .env.example."""
        key = self.llm_api_key.get_secret_value().strip()
        return not self.is_local_llm and key in ("", "your-key-here")


@lru_cache
def get_settings() -> Settings:
    return Settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]
