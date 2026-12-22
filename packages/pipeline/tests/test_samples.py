import pandas as pd

from pipeline.contracts import (
    BCB_SCHEMA,
    BINANCE_SCHEMA,
    bcb_payload_to_frame,
    binance_payload_to_frame,
)
from pipeline.samples import load_sample


def test_binance_sample_pages_are_contiguous_bounded_and_valid():
    pages = load_sample("binance_btcusdt")

    assert pages
    assert all(len(page["payload"]) <= 1_000 for page in pages)
    assert all(
        previous["window_end"] == following["window_start"]
        for previous, following in zip(pages, pages[1:], strict=False)
    )
    frame = pd.concat(
        [binance_payload_to_frame(page["payload"]) for page in pages],
        ignore_index=True,
    )
    BINANCE_SCHEMA.validate(frame, lazy=True)


def test_bcb_sample_passes_source_contract():
    pages = load_sample("bcb_usd_brl")

    assert len(pages) == 1
    BCB_SCHEMA.validate(bcb_payload_to_frame(pages[0]["payload"]), lazy=True)
