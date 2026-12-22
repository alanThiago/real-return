from copy import deepcopy

import pandera.pandas as pa
import pytest

from pipeline.contracts import (
    BCB_SCHEMA,
    BINANCE_SCHEMA,
    bcb_payload_to_frame,
    binance_payload_to_frame,
)

BINANCE_ROW = [
    1767225600000,
    "87648.21",
    "87849.26",
    "87632.74",
    "87809.23",
    "233.66",
    1767229199999,
    "20507946.76",
    44782,
    "150.35",
    "13196771.53",
    "0",
]
BCB_ROW = {"data": "01/12/2025", "valor": "5.3469"}


@pytest.mark.parametrize(
    ("index", "value", "rule"),
    [
        (1, "0", "greater_than"),
        (2, "87000", "high_greater_than_or_equal_to_low"),
        (2, "87640", "high_greater_than_or_equal_to_open"),
        (2, "87700", "high_greater_than_or_equal_to_close"),
        (3, "87700", "low_less_than_or_equal_to_open"),
        (3, "87820", "low_less_than_or_equal_to_close"),
        (5, "-1", "greater_than_or_equal_to"),
        (7, "-1", "greater_than_or_equal_to"),
        (8, -1, "greater_than_or_equal_to"),
        (6, 1767225599999, "close_time_after_open_time"),
    ],
)
def test_binance_contract_rejects_each_row_rule(index, value, rule):
    row = deepcopy(BINANCE_ROW)
    row[index] = value
    with pytest.raises(pa.errors.SchemaErrors, match=rule):
        BINANCE_SCHEMA.validate(binance_payload_to_frame([row]), lazy=True)


def test_binance_contract_accepts_valid_and_empty_payloads():
    BINANCE_SCHEMA.validate(binance_payload_to_frame([BINANCE_ROW]), lazy=True)
    BINANCE_SCHEMA.validate(binance_payload_to_frame([]), lazy=True)


def test_binance_contract_rejects_duplicate_open_time():
    with pytest.raises(pa.errors.SchemaErrors, match="field_uniqueness"):
        BINANCE_SCHEMA.validate(
            binance_payload_to_frame([BINANCE_ROW, BINANCE_ROW]), lazy=True
        )


def test_bcb_contract_accepts_valid_and_empty_payloads():
    BCB_SCHEMA.validate(bcb_payload_to_frame([BCB_ROW]), lazy=True)
    BCB_SCHEMA.validate(bcb_payload_to_frame([]), lazy=True)


def test_bcb_contract_rejects_nonpositive_rate():
    with pytest.raises(pa.errors.SchemaErrors, match="greater_than"):
        BCB_SCHEMA.validate(
            bcb_payload_to_frame([{"data": "01/12/2025", "valor": "0"}]),
            lazy=True,
        )


def test_bcb_contract_rejects_duplicate_quote_date():
    with pytest.raises(pa.errors.SchemaErrors, match="field_uniqueness"):
        BCB_SCHEMA.validate(bcb_payload_to_frame([BCB_ROW, BCB_ROW]), lazy=True)
