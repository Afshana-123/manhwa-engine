from pathlib import Path
from typing import Literal

import yaml
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.engines.source.options import ImportOptions

ROOT = Path(__file__).resolve().parents[2]


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Paths(Section):
    projects: Path
    exports: Path
    cache: Path
    logs: Path
    database: Path


class Render(Section):
    width: Literal[1920]
    height: Literal[1080]
    fps: Literal[30]
    video_codec: Literal["h264"]
    audio_codec: Literal["aac"]


class Audio(Section):
    sample_rate: PositiveInt
    music_gain_db: float


class Logging(Section):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    max_bytes: PositiveInt
    backups: PositiveInt


class Resources(Section):
    workers: PositiveInt
    min_free_mib: PositiveInt


class LLM(Section):
    provider: Literal["ollama", "cloud", "disabled"]
    base_url: AnyHttpUrl
    model: str | None = None
    api_key: SecretStr | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MANHWA_", env_nested_delimiter="__", extra="forbid", hide_input_in_errors=True
    )

    source: ImportOptions = ImportOptions()
    paths: Paths
    render: Render
    audio: Audio
    logging: Logging
    resources: Resources
    llm: LLM
    tts_provider: str
    storage_provider: str

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        return env_settings, dotenv_settings, init_settings


def merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for key, value in override.items():
        previous = result.get(key)
        result[key] = (
            merge(previous, value) if isinstance(previous, dict) and isinstance(value, dict)
            else value
        )
    return result


def read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as source:
        data = yaml.safe_load(source)
    if not isinstance(data, dict):
        raise TypeError("Configuration YAML must contain a mapping")
    return data


def load_settings(project_config: Path | None = None, *, root: Path = ROOT) -> Settings:
    values = read_yaml(ROOT / "config/default.yaml")
    global_config = root / "config/local.yaml"
    if global_config.is_file():
        values = merge(values, read_yaml(global_config))
    if project_config is not None:
        values = merge(values, read_yaml(project_config))
    return Settings(_env_file=root / ".env", **values)
