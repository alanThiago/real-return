from datetime import date

import pandas as pd
import pandera.pandas as pa


def bcb_payload_to_frame(payload: list[dict[str, str]]) -> pd.DataFrame:
    frame = pd.DataFrame(payload, columns=["data", "valor"]).rename(
        columns={"data": "quote_date", "valor": "rate"}
    )
    frame["quote_date"] = pd.to_datetime(
        frame["quote_date"], format="%d/%m/%Y"
    ).dt.date
    frame["rate"] = pd.to_numeric(frame["rate"]).astype("float64")
    return frame


BCB_SCHEMA = pa.DataFrameSchema(
    {
        "quote_date": pa.Column(date, unique=True),
        "rate": pa.Column(float, checks=pa.Check.gt(0)),
    },
    strict=True,
)
