from types import SimpleNamespace

from jinja2 import Environment
import pytest

from pipeline.ingestion import BCB_QUALITY_GATES, BINANCE_QUALITY_GATES
from pipeline.samples import load_sample
from pipeline.silver import loaded_range


ALL_QUALITY_GATES = BINANCE_QUALITY_GATES + BCB_QUALITY_GATES


class FakeTaskInstance:
    def __init__(self, interval):
        self.interval = interval

    def xcom_pull(self, task_ids):
        assert task_ids == "source.load_silver"
        return self.interval


def render_gate_sql(gate, interval):
    context = {
        "ti": FakeTaskInstance(interval),
        "task": SimpleNamespace(
            task_group=SimpleNamespace(group_id="source")
        ),
    }
    return Environment().from_string(gate.sql).render(context)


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


@pytest.mark.parametrize("gate", ALL_QUALITY_GATES, ids=lambda gate: gate.task_id)
def test_gate_sql_renders_real_nulls_for_an_empty_loaded_range(gate):
    rendered = render_gate_sql(
        gate, {"start": None, "end": None, "origin": None}
    )

    assert "None" not in rendered
    assert rendered.count("NULL::timestamptz") == 2
    assert "range_start IS NULL" in rendered
    assert "range_end IS NULL" in rendered


@pytest.mark.parametrize("gate", ALL_QUALITY_GATES, ids=lambda gate: gate.task_id)
def test_gate_sql_renders_a_filled_loaded_range(gate):
    rendered = render_gate_sql(
        gate,
        {
            "start": "2026-12-20T00:00:00+00:00",
            "end": "2026-12-21T00:00:00+00:00",
            "origin": "api",
        },
    )

    assert "'2026-12-20T00:00:00+00:00'::timestamptz" in rendered
    assert "'2026-12-21T00:00:00+00:00'::timestamptz" in rendered
    assert "NULL::timestamptz" not in rendered
