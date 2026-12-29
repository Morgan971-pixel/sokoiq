import json
import logging

import httpx
import pytest

from src.earnings import load_earnings
from src.company_rating import build_company_rating
from src.explain import explain, facts, find_problem, phrases, render
from tests.test_ratings_api import headlines, kq

KEY = "sk-ant-test-secret-key"
GOOD = "Kenya Airways is rated {rating}. Here, {driver}. Recent coverage was about losses and a cash shortage: {news}. In the latest results, {earnings}, while {price}."
SHOWN = (
    "Kenya Airways is rated HOLD, with a score of \u22120.44. Here, news moved the score most, pulling it down. "
    "Recent coverage was about losses and a cash shortage: there were 3 negative, 0 positive and 0 neutral headlines in the last 90 days. "
    "In the latest results, total income rose 9.1% and its loss widened 32.3% compared with a year earlier, while the share price fell 1.1% over 4 weeks."
)
ALL = "{rating} {driver} {earnings} {price} {news}"


def test_the_program_fills_in_every_figure_direction_and_rating():
    assert find_problem(GOOD, kq()) is None
    assert render(GOOD, kq()) == SHOWN


def test_a_phrase_that_starts_a_sentence_gets_a_capital():
    assert ". The share price fell" in render("Rated {rating}. {price}. {driver}. {earnings}. {news}.", kq())


@pytest.mark.parametrize("own", [
    "The loss reached Sh45bn, from Sh2bn.", "KES900 is fair.", "The loss reached 28bn shillings.", "It is worth 5.26m.", "It moved .5%.", "It moved 1e9.",
    "\u00bd of last year.", "It lost four-fifths.", "It lost tenfold.", "There were twelve stories.", "Losses doubled.", "It lost a third.", "\u0663 stories.", "Sixty stories.",
    "Its loss narrowed.", "Revenue fell.", "The share price rose.", "Profits are up.", "Trading got worse.", "Results were strong.",
    "It is really a BUY.", "It is really a buy.", "Holders should sell.", "Investors should wait.", "The shares are cheap.", "The target is close.",
    "It is bankrupt.", "Its managers face fraud charges.",
    "Visit cheapstocks.example", "See https://example.com", "**Bold**", "Line\nbreak", "{target}", "{rating}", "{",
    "Kenya Airways lost money. " * 40,
])
def test_the_models_own_words_may_not_add_figures_directions_ratings_or_links(own):
    assert find_problem(ALL, kq()) is None
    assert find_problem(f"{ALL} {own}", kq()) is not None


@pytest.mark.parametrize("missing", ["{rating}", "{driver}", "{earnings}", "{price}", "{news}"])
def test_every_phrase_is_required(missing):
    assert find_problem(ALL.replace(missing, ""), kq()) is not None


def test_a_serious_claim_is_allowed_only_when_a_headline_makes_it():
    c = kq()
    text = f"{ALL} Coverage was about a fraud case."
    assert find_problem(text, c) is not None
    c.headlines[0].text = "Kenya Airways fraud case opens"
    assert find_problem(text, c) is None


@pytest.mark.parametrize("earnings, price, news, words", [
    (0.2, -0.1, 1, "news moved the score most, pulling it up, and price pulled the other way"),
    (1.0, 0.2, 1, "earnings and news moved the score most, pulling it up"),
    (1.0, 0.2, -1, "earnings and news moved the score most, in opposite directions"),
    (0.0, 0.0, 0, "none of the scores moved the rating"),
    (-0.3, 0.1, None, "earnings moved the score most, pulling it down, and price pulled the other way"),
])
def test_the_main_driver_is_worked_out_by_the_program(earnings, price, news, words):
    c = kq()
    c.rating.earnings, c.rating.price, c.rating.news = earnings, price, news
    assert phrases(c)["driver"] == words


def test_a_loss_making_company_held_at_hold_says_why():
    c = build_company_rating("KQ", load_earnings()["KQ"].model_copy(update={"revenue_now": 200000}), kq(change=9).price, headlines(1, 1, 1))
    assert "loss_cap" in c.rating.flags
    assert "losing money is never rated BUY" in phrases(c)["rating"]


def test_headlines_are_sent_only_when_news_moved_the_score():
    assert "Headline 0" in facts(kq())
    too_few = build_company_rating("KQ", load_earnings()["KQ"], kq().price, headlines(1, 0, 0))
    assert too_few.rating.news == 0 and "Headline" not in facts(too_few)


def client(reply, seen=None):
    def handle(request):
        if seen is not None:
            seen.append(request)
        return reply(request)
    return httpx.AsyncClient(transport=httpx.MockTransport(handle))


def message(text, stop="end_turn"):
    content = [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": text}]
    return lambda r: httpx.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": "m", "content": content,
        "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
    })


async def test_a_good_explanation_is_shown_as_ai():
    seen = []
    got = await explain(kq(), KEY, http_client=client(message(GOOD), seen))
    assert (got.source, got.text) == ("ai", SHOWN)
    assert seen[0].headers["x-api-key"] == KEY
    assert json.loads(seen[0].content)["messages"][0]["content"] == facts(kq())


@pytest.mark.parametrize("reply", [
    message("Kenya Airways is rated {rating}. Profit fell 45%."),
    message(GOOD, stop="max_tokens"),
    message("", stop="refusal"),
])
async def test_an_unusable_explanation_becomes_the_standard_summary(reply):
    c = kq()
    got = await explain(c, KEY, http_client=client(reply))
    assert (got.source, got.text) == ("standard", c.summary)
    assert got.note


async def test_a_broken_rule_gets_one_more_try_with_the_reason():
    seen, answers = [], ["Kenya Airways is rated {rating}. Profit fell 45%.", GOOD]
    got = await explain(kq(), KEY, http_client=client(lambda r: message(answers[len(seen) - 1])(r), seen))
    assert (got.source, got.text) == ("ai", SHOWN)
    first, second = (json.loads(r.content)["messages"] for r in seen)
    assert second[0] == first[0]
    assert second[1]["role"] == "assistant" and second[1]["content"][-1]["text"] == answers[0]
    assert "does not use each phrase exactly once" in second[2]["content"]


async def test_there_are_never_more_than_two_tries():
    seen = []
    got = await explain(kq(), KEY, http_client=client(message("Profit fell 45%."), seen))
    assert got.source == "standard" and len(seen) == 2


@pytest.mark.parametrize("status, words", [(401, "did not accept"), (403, "not allowed"), (429, "limit"), (500, "did not answer"), (400, "refused")])
async def test_api_errors_give_a_plain_note_and_never_leak_the_key(status, words, caplog):
    caplog.set_level(logging.DEBUG)
    c = kq()
    reply = lambda r: httpx.Response(status, json={"type": "error", "error": {"type": "x", "message": f"bad key {KEY}"}})
    got = await explain(c, KEY, http_client=client(reply), max_retries=0)
    assert got.source == "standard" and got.text == c.summary
    assert words in got.note
    assert KEY not in got.model_dump_json() and KEY not in caplog.text


async def test_a_key_that_needs_a_workspace_says_so():
    reply = lambda r: httpx.Response(400, json={"type": "error", "error": {"type": "invalid_request_error", "message": "anthropic-workspace-id header is required"}})
    got = await explain(kq(), KEY, http_client=client(reply), max_retries=0)
    assert "workspace ID" in got.note


async def test_no_key_or_no_rating_makes_no_request():
    seen = []
    c = kq()
    assert (await explain(c, None, http_client=client(message(GOOD), seen))).source == "standard"
    unrated = build_company_rating("KQ", load_earnings()["KQ"], None, [])
    assert (await explain(unrated, KEY, http_client=client(message(GOOD), seen))).source == "standard"
    assert seen == []
