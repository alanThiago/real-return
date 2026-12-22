import json
from importlib.resources import files
from typing import Any

from core.sources import SOURCE_NAMES


def load_sample(source_name: str) -> list[dict[str, Any]]:
    if source_name not in SOURCE_NAMES:
        valid = ", ".join(sorted(SOURCE_NAMES))
        raise ValueError(f"unknown sample source {source_name!r}; valid names: {valid}")
    sample = files("pipeline.samples").joinpath(f"{source_name}.json")
    return json.loads(sample.read_text(encoding="utf-8"))
