from pipeline.ingestion import BCB_QUALITY_GATES, BINANCE_QUALITY_GATES
from pipeline.samples import load_sample
from pipeline.silver import loaded_range


def test_loaded_range_uses_first_and_last_written_page():
    windows = [
        {
            "start": "2025-01-01T00:00:00+00:00",
            "end": "2025-02-11T16:00:00+00:00",
            "origin": "api",
        },
        {
            "start": "2025-02-11T16:00:00+00:00",
            "end": "2025-03-25T08:00:00+00:00",
            "origin": "api",
        },
        {
            "start": "2025-03-25T08:00:00+00:00",
            "end": "2025-04-01T00:00:00+00:00",
            "origin": "api",
        },
    ]

    assert loaded_range(windows) == {
        "start": windows[0]["start"],
        "end": windows[-1]["end"],
        "origin": "api",
    }


def test_loaded_range_uses_sample_page_windows_instead_of_requested_window():
    sample_pages = load_sample("binance_btcusdt")
    written_windows = [
        {
            "start": page["window_start"],
            "end": page["window_end"],
            "origin": "sample",
        }
        for page in sample_pages
    ]

    assert loaded_range(written_windows) == {
        "start": sample_pages[0]["window_start"],
        "end": sample_pages[-1]["window_end"],
        "origin": "sample",
    }


def test_empty_written_pages_produce_an_empty_loaded_range():
    assert loaded_range([]) == {"start": None, "end": None, "origin": None}


def test_binance_declares_every_quality_gate_on_the_loaded_range():
    assert {gate.task_id for gate in BINANCE_QUALITY_GATES} == {
        "check_no_nulls",
        "check_unique_open_time",
        "check_positive_prices",
        "check_high_not_below_low",
        "check_no_hourly_gaps",
    }
    combined_sql = "\n".join(gate.sql for gate in BINANCE_QUALITY_GATES)
    assert "IS NULL" in combined_sql
    assert "HAVING count(*) > 1" in combined_sql
    assert "open <= 0 OR high <= 0 OR low <= 0 OR close <= 0" in combined_sql
    assert "high < low" in combined_sql
    assert "extract(epoch FROM (range_end - range_start))" in combined_sql
    assert all(".load_silver" in gate.sql for gate in BINANCE_QUALITY_GATES)


def test_bcb_declares_every_quality_gate_on_the_local_date_range():
    assert {gate.task_id for gate in BCB_QUALITY_GATES} == {
        "check_no_nulls",
        "check_positive_rate",
        "check_no_future_quote",
    }
    combined_sql = "\n".join(gate.sql for gate in BCB_QUALITY_GATES)
    assert "IS NULL" in combined_sql
    assert "rate <= 0" in combined_sql
    assert "quote_date >" in combined_sql
    assert "America/Sao_Paulo" in combined_sql
    assert all(".load_silver" in gate.sql for gate in BCB_QUALITY_GATES)
