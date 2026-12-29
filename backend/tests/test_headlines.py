from datetime import date
from html import escape

import httpx
import pytest

from src.headlines import fetch_headlines, names_company, parse_feed, score_headline

TODAY = date(2026, 12, 28)


# Headlines and cases from the Problem table in the upgrade spec.
def test_profit_fall_outweighs_revenue_growth_in_a_despite_clause():
    assert score_headline("Jubilee Holdings Half-Year Profit Falls 21% Despite Strong Revenue Growth") == -1


def test_profit_and_revenue_both_rising_is_positive():
    assert score_headline("Profit rises 11% on revenue growth of 8%") == 1


def test_a_forecast_is_not_a_result():
    assert score_headline("Analysts Forecast 27% Profit Growth for Safaricom") == 0


def test_profit_drop_is_negative():
    assert score_headline("KenGen profit drops 20%") == -1


def test_old_headline_is_ignored():
    xml = feed(("KenGen revenue rises 10% - Test", "Mon, 30 Oct 2023 08:00:00 GMT"), ("KenGen profit drops 20% - Test", "Tue, 01 Dec 2026 08:00:00 GMT"))
    assert [h.text for h in parse_feed("KEGN", xml, TODAY)] == ["KenGen profit drops 20%"]


@pytest.mark.parametrize("text, expected", [
    ("Kenya Airways loss narrows to Sh5bn", 1),
    ("Kenya Airways losses widen", -1),
    ("Kenya Airways posts Sh16bn loss", -1),
    ("Kenya Airways returns to profit", 1),
    ("KCB cuts costs", 1),
    ("KCB cuts dividend", -1),
    ("Safaricom issues profit warning", -1),
    ("Despite higher revenue, KenGen profit falls", -1),
    ("Safaricom revenue growth slows", -1),
    ("Equity Group surpasses 25m customers", 1),
    ("Equity Bank Hits 25 Million Customers Ahead of 2026 Target", 1),
    ("Safaricom\u2019s mobile subscriber market share crosses 70pc", 1),
    ("KenGen\u2019s Regional Drilling Revenues Plunge 84 Percent Following Exit From Ethiopia", -1),
    ("BAT stock falls 10pc after warning of factory closure", -1),
    ("Kenya Airways Hit by Everest Ransomware Attack", -1),
    ("Co-op Bank cuts Pesalink transfer charges to flat Ksh20", 0),
    ("Kenya Power Announces Power Cuts in 3 Counties on Tuesday", 0),
    ("KCB completes acquisition of 22.2pc stake in Pesapal", 0),
    ("Will KenGen profits rise this year?", 0),
    ("Safaricom holds annual general meeting", 0),
    ("KCB profit up, but costs also rise", 0),
    ("Co-op Bank profit after tax rises 27.2pc to Sh27.4bn in nine months", 1),
    ("Co-op Bank posts 27% jump in 9-month net profit to Ksh 27.4B, declares dividend", 1),
    ("Non-interest income lifts Equity Group\u2019s profit 32pc to Sh68bn", 1),
    ("Kenya Airways seeks $1.5 billion investment as profits slump on high fuel prices", -1),
    ("Kenya Airways warns of deeper 2026 losses over fuel costs and aircraft shortages", -1),
    ("BAT Kenya warns proposed tobacco laws could force factory closure", -1),
    ("Kenya Airways Shareholders Face 95% Dilution by 2027", -1),
    ("KCB responds after customer raises concerns over stock brokerage platform", 0),
    ("Equity Bank responds after customers raise alarm over delayed transaction reversals", 0),
    ("Equity Group develops AI tool to predict resignations and reduce staff turnover", 0),
    ("New way to book flights gives Safaricom customers up to 15% discount", 0),
    ("City county fined Sh20m for dumping waste at Kenya Power offices", 0),
])
def test_direction_decides_the_score(text, expected):
    assert score_headline(text) == expected


@pytest.mark.parametrize("ticker, text, expected", [
    ("EQTY", "Private equity deal with corporate climate data group causes investor disquiet", False),
    ("EQTY", "Financing the next era of mineral investment", False),
    ("EQTY", "Equity Group surpasses 25m customers", True),
    ("BAT", "Africa Eats\u2019 Nairobi IPO gets caught in a scandal", False),
    ("BAT", "BAT stock falls 10pc after warning of factory closure", True),
    ("BAT", "Bat found in Nairobi school", False),
    ("KEGN", "Major Companies That Changed Their CEOs in 2026", False),
    ("KPLC", "KPLC Announces Power Shutdowns in 3 Counties", True),
    ("COOP", "Co-op Bank CFO named", True),
])
def test_headline_must_name_the_company(ticker, text, expected):
    assert names_company(ticker, text) is expected


def feed(*items):
    body = "".join(
        f"<item><title>{escape(t)}</title><link>https://news.google.com/x{i}</link><pubDate>{d}</pubDate><source url='https://t.co.ke'>Test</source></item>"
        for i, (t, d) in enumerate(items)
    )
    return f"<rss><channel>{body}</channel></rss>"


DEC = "Tue, 01 Dec 2026 08:00:00 GMT"


def test_feed_keeps_source_date_link_and_score():
    [h] = parse_feed("KEGN", feed(("KenGen profit drops 20% - Test", DEC)), TODAY)
    assert (h.text, h.source, h.published, h.score) == ("KenGen profit drops 20%", "Test", date(2026, 12, 1), -1)
    assert h.url.startswith("https://")


def test_ninety_days_is_kept_and_ninety_one_is_not():
    xml = feed(("KenGen a - Test", "Tue, 29 Sep 2026 08:00:00 GMT"), ("KenGen b - Test", "Mon, 28 Sep 2026 08:00:00 GMT"))
    assert [h.text for h in parse_feed("KEGN", xml, TODAY)] == ["KenGen a"]


def test_repeated_stories_count_once():
    xml = feed(
        ("KCB completes acquisition of Pesapal stake - Test", DEC),
        ("KCB Completes Acquisition of PesaPal Stake - Test", DEC),
        ("KCB profit rises 9% - Test", DEC),
    )
    assert len(parse_feed("KCB", xml, TODAY)) == 2


def test_stylised_letters_are_read_and_data_pages_dropped():
    xml = feed(
        ("\U0001d46c\U0001d492\U0001d496\U0001d48a\U0001d495\U0001d49a Group profit rises - Test", DEC),
        ("Equity Group Holdings Limited Market Cap \u2013 NSEKE:EQTY - Test", DEC),
    )
    assert [h.text for h in parse_feed("EQTY", xml, TODAY)] == ["Equity Group profit rises"]


def test_a_parent_company_result_is_not_scored_as_the_company():
    [h] = parse_feed("EABL", feed(("Diageo Q1 Organic Net Sales Up 0.6% Excl. Impact Of EABL - Test", DEC)), TODAY)
    assert h.score == 0


def test_every_recent_headline_is_kept_newest_first():
    names = "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november oscar papa quebec romeo sierra tango".split()
    xml = feed(*[(f"KCB {n} {n}x {n}y - Test", f"{i + 1:02d} Dec 2026 08:00:00 GMT") for i, n in enumerate(names)])
    got = parse_feed("KCB", xml, TODAY)
    assert len(got) == 20
    assert got[0].published == date(2026, 12, 20) and got[-1].published == date(2026, 12, 1)


async def test_a_refused_request_is_an_error_and_never_no_news():
    transport = httpx.MockTransport(lambda r: httpx.Response(429))
    async with httpx.AsyncClient(transport=transport) as c:
        with pytest.raises(httpx.HTTPStatusError):
            await fetch_headlines("KCB", c, TODAY)


async def test_an_html_reply_is_an_error_and_never_no_news():
    transport = httpx.MockTransport(lambda r: httpx.Response(200, text="<html><body>Sorry</body></html>"))
    async with httpx.AsyncClient(transport=transport) as c:
        with pytest.raises(ValueError):
            await fetch_headlines("KCB", c, TODAY)


async def test_an_empty_feed_is_no_news():
    transport = httpx.MockTransport(lambda r: httpx.Response(200, text=feed()))
    async with httpx.AsyncClient(transport=transport) as c:
        assert await fetch_headlines("KCB", c, TODAY) == []


# Found by the independent review.
@pytest.mark.parametrize("text, expected", [
    ("KCB fails to grow profit in third quarter", 0),
    ("Safaricom profit not rising as costs bite", 0),
    ("KenGen misses profit growth goal", 0),
    ("KQ denies layoffs", 0),
    ("Safaricom denies data breach", 0),
    ("Kenya Airways posts Sh16bn loss, denies layoffs", -1),
    ("Kenya Power sinks into Sh3bn loss", -1),
    ("Jubilee swings to a half-year loss", -1),
    ("KenGen swings to profit from Sh2bn loss", 1),
    ("Safaricom stock hits record low", -1),
    ("Safaricom stock hits record high", 1),
    ("KCB shares fall to five-year low", -1),
    ("Kenya Airways loss falls to record low", 1),
    ("Safaricom Ethiopia losses drag down group profit", -1),
    ("Kenya Power raises prices for customers", 0),
])
def test_reversed_and_cancelled_phrasings(text, expected):
    assert score_headline(text) == expected


@pytest.mark.parametrize("ticker, text", [
    ("BAT", "BAT Bangladesh profit falls 40%"),
    ("JUB", "Jubilee Life Insurance Pakistan profit rises 20%"),
])
def test_companies_that_share_a_name_are_left_out(ticker, text):
    assert not names_company(ticker, text)
