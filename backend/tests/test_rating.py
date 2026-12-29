import pytest

from src.company_rating import moved
from src.rating import change_pct, rate, score_text


def score(revenue=0.0, profit=0.0, loss=False, price=0.0, news=0):
    return rate(revenue_change=revenue, profit_change=profit, loss_making=loss, price_change=price, news_score=news)


def test_change_against_a_profit():
    assert change_pct(120, 100) == pytest.approx(20)
    assert change_pct(80, 100) == pytest.approx(-20)


def test_a_growing_loss_is_negative_and_a_shrinking_loss_is_positive():
    assert change_pct(-16075, -12154) == pytest.approx(-32.26, abs=0.01)
    assert change_pct(-6000, -12000) == pytest.approx(50)
    assert change_pct(5, -10) == pytest.approx(150)


def test_kenya_airways_example():
    r = score(revenue=change_pct(81254, 74504), profit=change_pct(-16075, -12154), loss=True, price=-1.13, news=-1)
    assert r.earnings == pytest.approx(-0.193, abs=0.001)
    assert r.price == pytest.approx(-0.113)
    assert r.news == -1
    assert r.score == pytest.approx(-0.435, abs=0.001)
    assert r.label == "HOLD"


def test_score_is_the_equal_average_of_three_parts():
    r = score(revenue=30, profit=30, price=5, news=1)
    assert (r.earnings, r.price, r.news) == (0.5, 0.5, 1)
    assert r.score == pytest.approx(2 / 3)


@pytest.mark.parametrize("price,label", [(2.5, "BUY"), (2.4, "HOLD")])
def test_buy_starts_at_exactly_plus_half(price, label):
    assert score(revenue=15, profit=15, price=price, news=1).label == label


@pytest.mark.parametrize("price,label", [(-2.5, "SELL"), (-2.4, "HOLD")])
def test_sell_starts_at_exactly_minus_half(price, label):
    assert score(revenue=-15, profit=-15, price=price, news=-1).label == label


def test_parts_are_limited_to_plus_and_minus_one():
    assert score(revenue=500, profit=500, price=90).earnings == 1
    assert score(revenue=500, profit=500, price=90).price == 1
    assert score(revenue=-500, profit=-500, price=-90).earnings == -1
    assert score(revenue=-500, profit=-500, price=-90).price == -1


def test_a_company_losing_money_is_never_a_buy():
    r = score(revenue=60, profit=60, loss=True, price=10, news=1)
    assert r.score == 1
    assert r.label == "HOLD"
    assert "loss_cap" in r.flags


def test_a_company_losing_money_can_be_a_sell():
    assert score(revenue=-60, profit=-60, loss=True, price=-10, news=-1).label == "SELL"


def test_missing_price_or_earnings_gives_no_rating():
    for r in (score(price=None), score(revenue=None, profit=None), score(profit=None)):
        assert r.label == "NO_RATING"
        assert r.score is None
    assert "missing_price" in score(price=None).flags
    assert "missing_earnings" in score(profit=None).flags


def test_no_recent_news_averages_the_other_two():
    r = score(revenue=30, profit=30, price=5, news=None)
    assert r.news is None
    assert r.score == pytest.approx(0.5)
    assert r.label == "BUY"
    assert "no_recent_news" in r.flags


@pytest.mark.parametrize("x, words", [(2.25, "rose 2.3%"), (-2.25, "fell 2.3%"), (0.04, "did not change"), (32.26, "rose 32.3%")])
def test_percentages_round_the_same_way_as_the_site(x, words):
    assert moved(x) == words


@pytest.mark.parametrize("x, text", [(0.499667, "+0.499"), (-0.499667, "-0.499"), (0.4999999, "+0.499"), (0.5, "+0.50"), (0.496, "+0.496"), (-0.4354, "-0.44"), (0.0, "0.00"), (1, "+1.00")])
def test_a_score_under_the_threshold_never_looks_like_it_reached_it(x, text):
    assert score_text(x) == text
