import json
from importlib.resources import files
from typing import Any

SAMPLE_SOURCE_NAMES = {"binance_btcusdt", "bcb_usd_brl"}


def load_sample(source_name: str) -> list[dict[str, Any]]:
    if source_name not in SAMPLE_SOURCE_NAMES:
        valid = ", ".join(sorted(SAMPLE_SOURCE_NAMES))
        raise ValueError(f"unknown sample source {source_name!r}; valid names: {valid}")
    sample = files("pipeline.samples").joinpath(f"{source_name}.json")
    return json.loads(sample.read_text(encoding="utf-8"))
