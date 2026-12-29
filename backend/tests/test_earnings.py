import json

import pytest

from src.earnings import load_earnings

ROW = {
    "ticker": "KQ", "company": "Kenya Airways", "period": "Half year to 30 Jun 2026", "published": "2026-08-25",
    "revenue_label": "Total income", "revenue_now": 81254, "revenue_prior": 74504, "profit_now": -16075,
    "profit_prior": -12154, "source_type": "company", "sources": [{"label": "Results", "url": "https://example.com/r.pdf"}],
    "note": "", "checked": True,
}


def table(tmp_path, *rows):
    path = tmp_path / "earnings.json"
    path.write_text(json.dumps({"unit": "KES millions", "rows": rows}))
    return path


def test_calculates_changes_and_spots_a_loss(tmp_path):
    kq = load_earnings(table(tmp_path, ROW))["KQ"]
    assert kq.revenue_change == pytest.approx(9.06, abs=0.01)
    assert kq.profit_change == pytest.approx(-32.26, abs=0.01)
    assert kq.loss_making is True


def test_unchecked_rows_are_left_out(tmp_path):
    assert load_earnings(table(tmp_path, {**ROW, "checked": False})) == {}


@pytest.mark.parametrize("bad", [{"sources": []}, {"revenue_prior": 0}, {"profit_prior": 0}, {"sources": [{"label": "x", "url": "javascript:alert(1)"}]}])
def test_rejects_rows_that_cannot_be_traced_or_calculated(tmp_path, bad):
    with pytest.raises(ValueError):
        load_earnings(table(tmp_path, {**ROW, **bad}))


def test_rejects_duplicate_companies(tmp_path):
    with pytest.raises(ValueError):
        load_earnings(table(tmp_path, ROW, ROW))


def test_the_real_table_loads_and_kenya_airways_is_checked():
    assert "KQ" in load_earnings()
