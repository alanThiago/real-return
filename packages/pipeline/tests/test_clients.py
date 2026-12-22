from datetime import datetime, timezone

from pipeline.clients.binance import paginate_window


def test_binance_paginates_2160_hours_without_gaps_or_overlap():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    end = datetime(2025, 4, 1, tzinfo=timezone.utc)
    pages = list(paginate_window(start, end))
    assert len(pages) == 3
    assert [int((page_end - page_start).total_seconds() / 3600) for page_start, page_end in pages] == [1000, 1000, 160]
    assert pages[0][0] == start
    assert pages[-1][1] == end
    assert pages[0][1] == pages[1][0]
    assert pages[1][1] == pages[2][0]
