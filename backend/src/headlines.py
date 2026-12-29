"""Recent headlines that name a company, each scored +1, 0 or -1 by a fixed set of rules.

A direction word ("falls") counts only next to a business measure ("profit"), and the pair decides
the sign: a falling profit is bad, a falling loss is good. A few plain events also count. Anything
else scores 0. Failed requests raise, so an outage is never mistaken for "no recent news".
"""
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

import httpx

from src.company_rating import Headline

MAX_AGE_DAYS = 90
FEED_URL = "https://news.google.com/rss/search"
USER_AGENT = {"User-Agent": "SokoIQ/1.0"}

# Search text, then the pattern a headline must contain. Patterns are case-sensitive, so
# "BAT" does not match "bat" and "Equity Group" does not match "private equity".
COMPANIES = {
    "SCOM": ("Safaricom", r"\bSafaricom\b|\bSAFARICOM\b"),
    "EQTY": ('"Equity Group"', r"\bEquity (?:Group|Bank|Holdings)\b"),
    "KCB": ('"KCB Group"', r"\bKCB\b"),
    "EABL": ('"East African Breweries" OR EABL', r"\bEast African Breweries\b|\bEABL\b"),
    "KEGN": ("KenGen", r"\bKen[Gg]en\b|\bKENGEN\b"),
    "COOP": ('"Co-operative Bank" OR "Co-op Bank" Kenya', r"\bCo-?op(?:erative)? Bank\b"),
    "BAT": ('"BAT Kenya"', r"\bBAT\b|\bBritish American Tobacco Kenya\b"),
    "KQ": ('"Kenya Airways" OR KQ', r"\bKenya Airways\b|\bKQ\b"),
    "JUB": ('"Jubilee Holdings" OR "Jubilee Insurance"', r"\bJubilee (?:Holdings|[Ii]nsurance|Health|Life)\b"),
    "KPLC": ('"Kenya Power" OR KPLC', r"\bKenya Power\b|\bKPLC\b"),
}

# A parent company's own results say nothing about the listed company.
OTHER_RESULTS = {"EABL": re.compile(r"\bDiageo (?:Q\d|H\d|half|full|annual|organic|net|sales|profit)", re.I)}

# Companies that share the name but are listed elsewhere.
NAMESAKES = {
    "BAT": re.compile(r"\b(?:Bangladesh|Nigeria|Pakistan|Malaysia|Zimbabwe|Uganda|Ghana|Sri Lanka)\b"),
    "JUB": re.compile(r"\bPakistan\b|\bPSX\b|\bKarachi\b"),
}

DATA_PAGE = re.compile(r"\bmarket cap\b|\bstock analysis\b|\bstock price\b|\bshare price today\b|\b(?:NSEKE|UGSE|NASE):", re.I)

UP = re.compile(r"(?:ris(?:e|es|ing)|rose|gr(?:ow|ows|ew|owing|owth)|jump(?:s|ed)?|surg(?:e|es|ed|ing)|soar(?:s|ed|ing)?|climb(?:s|ed|ing)?|gain(?:s|ed)?|increas(?:e|es|ed|ing)|up|higher|improv(?:e|es|ed|ing)|doubl(?:e|es|ed)|tripl(?:e|es|ed)|rall(?:y|ies|ied)|surpass(?:es|ed)?|cross(?:es|ed)?|exceed(?:s|ed)?|hits|expand(?:s|ed)?|boost(?:s|ed)?|rebound(?:s|ed)?|rais(?:e|es|ed)|widen(?:s|ed|ing)?|swell(?:s|ed)?|record|strong(?:er)?|lift(?:s|ed)?|deep(?:er|en|ens|ened))$")
DOWN = re.compile(r"(?:fall(?:s|ing|en)?|fell|drop(?:s|ped|ping)?|declin(?:e|es|ed|ing)|plung(?:e|es|ed|ing)|sink(?:s|ing)?|sank|slump(?:s|ed)?|slip(?:s|ped)?|tumbl(?:e|es|ed)|dip(?:s|ped)?|shrink(?:s|ing)?|shrank|decreas(?:e|es|ed)|lower|down|cut(?:s|ting)?|reduc(?:e|es|ed)|slash(?:es|ed)?|narrow(?:s|ed|ing)?|eas(?:e|es|ed)|halv(?:e|es|ed)|slow(?:s|ed|ing)?|weak(?:er|en|ens|ened)?|erod(?:e|es|ed)|trim(?:s|med)?)$")
# These act on the word after them: "raises dividend" counts, "customers raise alarm" does not.
ACTS_FORWARD = re.compile(r"(?:raises?|lifts?|boosts?|cuts|reduces?|slash(?:es)?|trims?)$")
GOOD_WHEN_UP = re.compile(r"(?:profits?|profitability|earnings|revenues?|turnover|income|sales|dividends?|payouts?|customers|subscribers?|passengers|market-share|share-price|stock|shares|deposits|margins?|ebitda)$")
BAD_WHEN_UP = re.compile(r"(?:loss|losses|debts?|costs?|expenses|npls?|bad-loans|defaults|arrears|complaints)$")

NOT_A_RESULT = re.compile(r"\b(?:forecasts?|expect(?:s|ed)?|predict(?:s|ed)?|projected|projects|could|might|aims?|eyes|targets|seeks|plans?|den(?:y|ies|ied))\b", re.I)
# "Fails to grow profit" and "denies layoffs" reverse or cancel what follows.
CANCELLED = re.compile(r"\b(?:not|never|no|fails?|failed|miss(?:es|ed)?|den(?:y|ies|ied))\b|n[\u2019']t\b", re.I)
INTO_LOSS = re.compile(r"\b(?:(?:sinks?|sank|slips?|slipped|falls?|fell|plunges?|plunged|slides?|slid|tumbles?|tumbled|drops?|dropped) into|(?:swings?|swung|turns?|turned|moves?|moved) (?:in)?to) (?:(?!from\b|profit\b)\S+ ){0,4}loss(?:es)?\b", re.I)
SUBORDINATE = re.compile(r"\b(?:despite|even as|even though|although)\b", re.I)
CLAUSE_END = re.compile(r"[,;:|]|\s[\u2013\u2014-]\s|\b(?:as|amid|after|following|but|while|on|and)\b", re.I)

BAD_EVENT = re.compile(
    r"\bransomware\b|\bcyber-?attack\b|\bdata breach\b|\blayoffs?\b|\bretrench|\bjob cuts\b"
    r"|\bto shut down\b|\bshutdown over\b|\bthreatens closure\b|\brisks closure\b|\b(?:factory|force) closure\b|\bdilution\b|\binsolven|\bcourt setback\b"
    r"|\b(?:posts?|posted|reports?|reported|records?|recorded|sinks? into|slips? into)\b[^,;]*\bloss(?:es)?\b", re.I)
GOOD_EVENT = re.compile(r"\b(?:returns?|swings?|back) to (?:a )?profit|\brating upgrade\b", re.I)


def names_company(ticker: str, text: str) -> bool:
    other = NAMESAKES.get(ticker)
    return re.search(COMPANIES[ticker][1], text) is not None and not (other and other.search(text))


def _main_clause(text: str) -> str:
    """Drops the side point: "X falls despite Y" and "Despite Y, X falls" both keep only X."""
    m = SUBORDINATE.search(text)
    if not m:
        return text
    if text[:m.start()].strip():
        return text[:m.start()]
    return text.partition(",")[2] or text


def _pair_scores(clause: str) -> list[int]:
    if INTO_LOSS.search(clause):
        return [-1]
    text = clause.lower()
    text = re.sub(r"(?:\b(?:hits?|touch(?:es|ed)|reach(?:es|ed)|at|to) )?(?:a )?\b(?:record|all-time|new|[\w-]+-(?:year|month|week)) lows?\b", "plunges", text)
    text = re.sub(r"\bdrag\w* down\b", "cuts", text)
    text = re.sub(r"\brais\w+ (?:\w+ )?(?:prices?|tariffs?|fees?|charges|bills)\b", "", text)
    text = re.sub(r"\bup to\b|\bstaff turnover\b|\brais\w+ (?:concerns?|alarm|questions?)\b", "", text)
    for phrase in ("market share", "share price", "bad loans"):
        text = text.replace(phrase, phrase.replace(" ", "-"))
    words = re.findall(r"(?<![a-z\d-])[a-z][a-z-]*", text)
    measures = [(i, 1 if GOOD_WHEN_UP.match(w) else -1) for i, w in enumerate(words) if GOOD_WHEN_UP.match(w) or BAD_WHEN_UP.match(w)]
    moves = [(i, 1 if UP.match(w) else -1) for i, w in enumerate(words) if UP.match(w) or DOWN.match(w)]
    # In "revenue growth slows" the last word is the news, so a noun of movement yields to it.
    moves = [(i, d) for n, (i, d) in enumerate(moves) if not (words[i] in ("growth", "decline") and n + 1 < len(moves) and moves[n + 1][0] - i == 1)]
    out = []
    for i, direction in moves:
        usable = [m for m in measures if m[0] > i] if ACTS_FORWARD.match(words[i]) else measures
        near = min(usable, key=lambda m: abs(m[0] - i), default=None)
        if near and abs(near[0] - i) <= 4:
            out.append(direction * near[1])
    return out


def score_headline(text: str) -> int:
    main = _main_clause(unicodedata.normalize("NFKC", text))
    main = re.sub(r"\b(?:before|after) tax\b", "", main, flags=re.I)
    if re.search(r"profit warning", main, re.I):
        return -1
    if main.rstrip().endswith("?"):
        return 0
    scores = [s for clause in CLAUSE_END.split(main) if not NOT_A_RESULT.search(clause) and not CANCELLED.search(clause) for s in _pair_scores(clause)]
    if not scores:
        if CANCELLED.search(main):
            main = ", ".join(c for c in CLAUSE_END.split(main) if not CANCELLED.search(c))
        scores = [-1] * bool(BAD_EVENT.search(main)) + [1] * bool(GOOD_EVENT.search(main))
    total = sum(scores)
    return (total > 0) - (total < 0)


def _story(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))


def _same_story(a: set[str], b: set[str]) -> bool:
    return len(a & b) >= 0.6 * len(a | b)


def parse_feed(ticker: str, xml: str, today: date) -> list[Headline]:
    """The newest headlines from the last 90 days that name the company, repeats removed."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise ValueError("The news reply was not a feed.") from e
    if root.tag != "rss":
        raise ValueError("The news reply was not a feed.")
    found: list[Headline] = []
    for item in root.iter("item"):
        source = (item.findtext("source") or "").strip()
        title = " ".join(unicodedata.normalize("NFKC", item.findtext("title") or "").split()).removesuffix(f" - {source}")
        url = (item.findtext("link") or "").strip()
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "").date()
        except ValueError:
            continue
        recent = today - timedelta(days=MAX_AGE_DAYS) <= published <= today + timedelta(days=1)
        if not (recent and url.startswith("https://") and names_company(ticker, title)) or DATA_PAGE.search(title):
            continue
        other = OTHER_RESULTS.get(ticker)
        score = 0 if other and other.search(title) else score_headline(title)
        found.append(Headline(text=title, source=source or "Google News", url=url, published=published, score=score))
    found.sort(key=lambda h: h.published, reverse=True)
    kept: list[Headline] = []
    for h in found:
        if not any(_same_story(_story(h.text), _story(k.text)) for k in kept):
            kept.append(h)
    return kept


async def fetch_headlines(ticker: str, client: httpx.AsyncClient, today: date) -> list[Headline]:
    query = f"{COMPANIES[ticker][0]} when:{MAX_AGE_DAYS}d"
    r = await client.get(FEED_URL, params={"q": query, "hl": "en-KE", "gl": "KE", "ceid": "KE:en"}, headers=USER_AGENT, follow_redirects=True)
    r.raise_for_status()
    return parse_feed(ticker, r.text, today)
