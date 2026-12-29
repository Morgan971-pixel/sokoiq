import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { LiveRun } from "@/components/site/LiveRun";
import { ScoreTrack, Zones } from "@/components/site/ScoreTrack";
import { Shell } from "@/components/site/Shell";
import { formatDate, formatPct, formatScore, getRating, labelText, profitFact, type CompanyRating } from "@/lib/ratings";

const load = cache(getRating);
type Props = { params: Promise<{ ticker: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const c = await load((await params).ticker).catch(() => null);
  return { title: c ? `${c.company}: ${labelText(c.rating.label)}` : "Company" };
}

type Headline = CompanyRating["headlines"][number];

const newsFact = (hs: Headline[]) => {
  const up = hs.filter((h) => h.score > 0).length;
  const down = hs.filter((h) => h.score < 0).length;
  return `${up} positive, ${down} negative, ${hs.length - up - down} neutral`;
};

const newsRule = (news: number | null, hs: Headline[]) =>
  news === 0 && hs.reduce((sum, h) => sum + h.score, 0) !== 0
    ? "Too few were positive or negative to count, so news scores 0."
    : "The larger side sets the score.";

function SourceLink({ href, children }: { href: string; children: React.ReactNode }) {
  return <a href={href} target="_blank" rel="noopener noreferrer" className="text-buy underline underline-offset-2">{children}</a>;
}

function Part({ name, fact, score, children }: { name: string; fact: string; score: number | null; children: React.ReactNode }) {
  return (
    <div className="grid gap-x-8 gap-y-1 border-b border-rule py-5 md:grid-cols-[1fr_1.3fr_4rem] md:items-center">
      <div>
        <div className="flex justify-between gap-4"><h2 className="font-bold">{name}</h2><b className="tabular-nums md:hidden">{formatScore(score)}</b></div>
        <p>{fact}</p>
        <div className="text-sm text-muted">{children}</div>
      </div>
      <ScoreTrack score={score} name={name} />
      <b className="hidden text-right tabular-nums md:block">{formatScore(score)}</b>
    </div>
  );
}

function Parts({ c }: { c: CompanyRating }) {
  const { rating: r, earnings: e, price: p } = c;
  return (
    <section aria-label="How the rating adds up" className="-mt-5 rounded-lg bg-white p-5 sm:p-8">
      <Part name="Earnings" score={r.earnings} fact={e ? `${e.revenue_label} ${formatPct(e.revenue_change)}, ${profitFact(e)}` : "No checked results yet"}>
        {e && (
          <>
            <p>{e.period}, compared with a year earlier. Published {formatDate(e.published)}.</p>
            <ul>{e.sources.map((s) => <li key={s.url}><SourceLink href={s.url}>{s.label}</SourceLink></li>)}</ul>
          </>
        )}
      </Part>
      <Part name="Price" score={r.price} fact={p?.change_4w_pct == null ? "4-week change not available" : `${formatPct(p.change_4w_pct)} over 4 weeks`}>
        {p && <p>{p.kes !== null && `KES ${p.kes.toFixed(2)} on ${formatDate(p.trade_date)}. `}<SourceLink href={p.url}>{p.source}</SourceLink></p>}
      </Part>
      <Part name="News" score={r.news} fact={!p ? "Not collected yet" : r.news === null ? "No recent news" : newsFact(c.headlines)}>
        {p && <p>{c.headlines.length > 0 ? <><a href="#headlines" className="text-buy underline underline-offset-2">See the headlines</a> from the last 90 days. {newsRule(r.news, c.headlines)}</> : "Nothing naming the company in the last 90 days"}</p>}
      </Part>
      <div className="grid gap-x-8 gap-y-2 pt-5 md:grid-cols-[1fr_1.3fr_4rem] md:items-center">
        <div className="flex justify-between gap-4 text-xl font-bold"><h2>Average</h2><span className="tabular-nums md:hidden">{formatScore(r.score)}</span></div>
        <div><ScoreTrack score={r.score} name="Average" large /><Zones /></div>
        <b className="hidden text-right text-xl tabular-nums md:block">{formatScore(r.score)}</b>
      </div>
      <p className="mt-5 text-sm text-muted">BUY at +0.50 or above, SELL at {"\u2212"}0.50 or below. <Link href="/how-it-works" className="text-buy underline underline-offset-2">How the scores work</Link>.</p>
    </section>
  );
}

function HeadlineList({ items }: { items: Headline[] }) {
  return (
    <ul className="divide-y divide-rule border-y border-rule">
      {items.map((h) => (
        <li key={h.url} className="grid grid-cols-[minmax(0,1fr)_auto] gap-4 py-3">
          <div className="break-words"><SourceLink href={h.url}>{h.text}</SourceLink><p className="text-sm text-muted">{h.source}, {formatDate(h.published)}</p></div>
          <b className="tabular-nums">{h.score > 0 ? "+1" : h.score < 0 ? "\u22121" : "0"}</b>
        </li>
      ))}
    </ul>
  );
}

function Headlines({ items }: { items: Headline[] }) {
  const scored = items.filter((h) => h.score !== 0);
  const neutral = items.filter((h) => h.score === 0);
  return (
    <section id="headlines">
      <h2 className="mb-2 text-2xl font-bold">Headlines</h2>
      <p className="mb-3 text-sm text-muted">Scored by fixed word rules, such as a falling profit or a rising dividend. Each one links to its source.</p>
      {scored.length > 0 && <HeadlineList items={scored} />}
      {neutral.length > 0 && (
        <details className="mt-4" open={scored.length === 0}>
          <summary className="cursor-pointer py-2 font-semibold text-buy">{neutral.length} neutral {neutral.length === 1 ? "headline" : "headlines"}</summary>
          <HeadlineList items={neutral} />
        </details>
      )}
    </section>
  );
}

export default async function CompanyPage({ params }: Props) {
  const { ticker } = await params;
  let c: CompanyRating | null;
  try {
    c = await load(ticker);
  } catch {
    return (
      <Shell band={<h1 className="mt-6 text-3xl font-bold sm:text-5xl">Ratings are not loading</h1>}>
        <p className="mt-8">The ratings service did not answer. Please refresh in a minute.</p>
      </Shell>
    );
  }
  if (!c) notFound();
  const { rating: r } = c;
  return (
    <Shell
      band={
        <div className="mt-6 flex flex-wrap items-end justify-between gap-6">
          <div>
            <p className="text-band-soft">{c.ticker}, {c.sector}</p>
            <h1 className="text-3xl font-bold leading-tight sm:text-5xl">{c.company}</h1>
            {c.out_of_date && c.price && <p className="mt-2 inline-block rounded bg-white px-2 py-0.5 text-sm font-bold text-sell">Out of date: prices from {formatDate(c.price.trade_date)}</p>}
          </div>
          <p className="text-4xl font-bold tabular-nums sm:text-6xl">{labelText(r.label)}{r.score !== null && <span className="font-normal text-band-soft"> {formatScore(r.score)}</span>}</p>
        </div>
      }
    >
      <Parts c={c} />
      <div className="mt-10 grid gap-10 md:grid-cols-2 [&>*]:min-w-0">
        <div className="space-y-10">
          <section><h2 className="mb-2 text-2xl font-bold">Why this rating</h2><p>{c.summary}</p><p className="mt-3"><Link href={`/record?company=${c.ticker}`} className="text-buy underline underline-offset-2">Past ratings for {c.company}</Link></p>{c.earnings?.note && <p className="mt-3 text-sm text-muted">About the earnings figures: {c.earnings.note}</p>}</section>
          <LiveRun key={c.ticker} ticker={c.ticker} />
        </div>
        {c.headlines.length > 0 && <Headlines items={c.headlines} />}
      </div>
    </Shell>
  );
}
