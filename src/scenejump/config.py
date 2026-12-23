"""Runtime settings and structured stderr diagnostics."""

import json
import logging
import math
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database: Path
    preroll: float = 2.0
    model: str = "base"
    device: str = "cpu"

    def __post_init__(self) -> None:
        if (
            type(self.preroll) not in (int, float)
            or not math.isfinite(self.preroll)
            or self.preroll < 0
        ):
            raise ValueError("preroll must be a finite non-negative number")
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must be a non-empty name or path")
        if self.device not in ("cpu", "cuda", "auto"):
            raise ValueError("device must be cpu, cuda or auto")


def load_settings() -> Settings:
    home = (
        Path(os.environ.get("SCENEJUMP_HOME", "~/.scenejump")).expanduser().absolute()
    )
    try:
        with (home / "config.toml").open("rb") as stream:
            data = tomllib.load(stream)
    except FileNotFoundError:
        data = {}
    if unknown := data.keys() - {"database", "preroll", "model", "device"}:
        raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
    name = data.pop("database", "index.sqlite3")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("database must be a path")
    return Settings(home / Path(name).expanduser(), **data)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
        )


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("scenejump")
    logger.handlers = [handler]
    logger.setLevel(logging.WARNING)
    logger.propagate = False
