from datetime import date

import httpx
import pytest

from src.prices import fetch_price, parse_price

# Same shape as the source page, which leaves its table cells unclosed.
PAGE = """<html><body>
<table><thead><tr><th title=1-Week>1WK<th title=4-Week>4WK<th title=3-Month>3MO<tbody><tr><td class=lo>-7%<td class=lo>-13.3%<td class=hi>+20.8%</table>
<table data-hist><thead><tr><th>Date<th>Volume<th>Close<th>Change<th>Change%<tbody>
<tr><td>2026-03-27<td>2,351,861<td>1,015.95<td class=lo>-0.05<td class=lo>-0.31%
<tr><td>2026-03-26<td>1,474,306<td>16.00<td class=lo>-0.55<td class=lo>-3.32%</table>
<table data-comp><thead><tr><th>Code<th>Name<th>M. Cap.<th>Close<th>YTD<tbody><tr><td>KEGN<td>KenGen Plc<td>58.6B<td>8.88<td>-3.27%</table>
</body></html>"""


def test_reads_price_four_week_change_and_the_sources_own_trade_date():
    p = parse_price("KPLC", PAGE)
    assert (p.kes, p.change_4w_pct, p.trade_date) == (1015.95, -13.3, date(2026, 3, 27))
    assert p.source == "afx.kwayisi.org"
    assert p.url == "https://afx.kwayisi.org/nse/kplc.html"


def test_an_absent_four_week_change_is_missing_and_never_zero():
    assert parse_price("KPLC", PAGE.replace("-13.3%", "-")).change_4w_pct is None


@pytest.mark.parametrize("html", ["<html>Down for maintenance</html>", PAGE.replace("2026-03-27", "n/a"), PAGE.replace("1,015.95", "-")])
def test_a_page_without_a_dated_price_is_an_error(html):
    with pytest.raises(ValueError):
        parse_price("KPLC", html)


@pytest.mark.parametrize("close", ["nan", "inf", "0", "-5"])
def test_an_impossible_price_is_an_error(close):
    with pytest.raises(ValueError):
        parse_price("KPLC", PAGE.replace("1,015.95", close))


@pytest.mark.parametrize("change", ["nan%", "inf%"])
def test_a_four_week_change_that_is_not_a_number_is_missing(change):
    assert parse_price("KPLC", PAGE.replace("-13.3%", change)).change_4w_pct is None


def test_a_fall_of_more_than_everything_is_an_error():
    with pytest.raises(ValueError):
        parse_price("KPLC", PAGE.replace("-13.3%", "-101%"))


async def test_an_outage_is_an_error():
    def down(request):
        raise httpx.ConnectTimeout("timed out")

    async with httpx.AsyncClient(transport=httpx.MockTransport(down)) as c:
        with pytest.raises(httpx.TransportError):
            await fetch_price("KPLC", c)
