import json
from datetime import datetime, timedelta, timezone
from importlib.resources import files

from pipeline.ingestion import SOURCES
from pipeline.ingestion.windows import serialize_window

SNAPSHOT_DAYS = 90


def refresh_samples() -> None:
    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    window = serialize_window(end - timedelta(days=SNAPSHOT_DAYS), end)
    destination = files("pipeline.samples")
    for source_name, source_config in SOURCES.items():
        pages = source_config.client(window)
        destination.joinpath(f"{source_name}.json").write_text(
            json.dumps(pages, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    refresh_samples()
