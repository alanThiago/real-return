import pandas as pd
import pandera.pandas as pa

COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "trade_count",
    "taker_buy_base_volume",
    "taker_buy_quote_volume",
    "unused",
]
OUTPUT_COLUMNS = COLUMNS[:9]


def binance_payload_to_frame(payload: list[list[object]]) -> pd.DataFrame:
    frame = pd.DataFrame(payload, columns=COLUMNS)[OUTPUT_COLUMNS]
    frame["open_time"] = pd.to_datetime(
        frame["open_time"], unit="ms", utc=True
    ).astype("datetime64[ns, UTC]")
    frame["close_time"] = pd.to_datetime(
        frame["close_time"], unit="ms", utc=True
    ).astype("datetime64[ns, UTC]")
    for column in ("open", "high", "low", "close", "volume", "quote_volume"):
        frame[column] = pd.to_numeric(frame[column]).astype("float64")
    frame["trade_count"] = pd.to_numeric(frame["trade_count"]).astype("int64")
    return frame


BINANCE_SCHEMA = pa.DataFrameSchema(
    {
        "open_time": pa.Column(pd.DatetimeTZDtype(unit="ns", tz="UTC"), unique=True),
        "open": pa.Column(float, checks=pa.Check.gt(0)),
        "high": pa.Column(float, checks=pa.Check.gt(0)),
        "low": pa.Column(float, checks=pa.Check.gt(0)),
        "close": pa.Column(float, checks=pa.Check.gt(0)),
        "volume": pa.Column(float, checks=pa.Check.ge(0)),
        "close_time": pa.Column(pd.DatetimeTZDtype(unit="ns", tz="UTC")),
        "quote_volume": pa.Column(float, checks=pa.Check.ge(0)),
        "trade_count": pa.Column(int, checks=pa.Check.ge(0)),
    },
    checks=[
        pa.Check(lambda df: df["high"] >= df["low"], name="high_greater_than_or_equal_to_low"),
        pa.Check(lambda df: df["high"] >= df["open"], name="high_greater_than_or_equal_to_open"),
        pa.Check(lambda df: df["high"] >= df["close"], name="high_greater_than_or_equal_to_close"),
        pa.Check(lambda df: df["low"] <= df["open"], name="low_less_than_or_equal_to_open"),
        pa.Check(lambda df: df["low"] <= df["close"], name="low_less_than_or_equal_to_close"),
        pa.Check(lambda df: df["close_time"] > df["open_time"], name="close_time_after_open_time"),
    ],
    strict=True,
)
