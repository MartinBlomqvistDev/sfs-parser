# Settings for fetching statute text, read from YAML rather than written into the
# code. The package ships a default file; a caller can pass its own to point at
# another mirror, change the timeout or move the cache.

from importlib import resources
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class Settings(BaseModel):
    """Where statute text is fetched from and where it is cached."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    base_url: HttpUrl = Field(description="Base URL of riksdagen's document API")
    timeout_seconds: float = Field(gt=0, description="HTTP timeout per request")
    cache_dir: Path = Field(description="Directory fetched statute text is written to")


def load_settings(path: Path | None = None) -> Settings:
    """Load settings from a YAML file, or the packaged defaults.

    Args:
        path: A YAML file with the fields of ``Settings``. When None, the
            ``settings.yaml`` shipped with the package is used.

    Returns:
        Validated settings.

    Raises:
        pydantic.ValidationError: If a field is missing, unknown or invalid.
    """
    if path is None:
        raw = resources.files("sfs_parser").joinpath("settings.yaml").read_text(encoding="utf-8")
    else:
        raw = path.read_text(encoding="utf-8")
    return Settings.model_validate(yaml.safe_load(raw))
