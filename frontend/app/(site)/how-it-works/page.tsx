import type { Metadata } from "next";
import Link from "next/link";
import { ScoreTrack, Zones } from "@/components/site/ScoreTrack";
import { Shell } from "@/components/site/Shell";
import { formatDate, formatScore, getRating, labelText, type CompanyRating } from "@/lib/ratings";
import { workedExample } from "@/lib/workedExample";

export const metadata: Metadata = { title: "How it works" };
export const dynamic = "force-dynamic";

/** Kenya Airways makes a clear example: sales rose while its loss grew, so the two halves of earnings disagree. */
const EXAMPLE = "KQ";

const SCORES = [
  { name: "Earnings", rule: "The average of the year-on-year changes in revenue and profit after tax, divided by 60.", full: "60% or more scores the maximum." },
  { name: "Price", rule: "The 4-week change in the share price, divided by 10.", full: "10% or more scores the maximum." },
  { name: "News", rule: "+1 if positive headlines outnumber negative ones over the last 90 days, and \u22121 if negative ones lead.", full: "A tie, or fewer than 3 scored headlines, gives 0." },
];

const AGENTS = [
  ["Filing analyst", "reads the latest published results."],
  ["Market analyst", "reads the latest closing price and 4-week change."],
  ["News analyst", "collects and scores recent headlines."],
  ["Memo writer", "applies the formula and writes the summary."],
];

const SCOPE = [
  ["Weights", "The equal weights and the 60% and 10% scales are assumptions and have not been backtested."],
  ["News", "The news score often decides whether a company reaches BUY or SELL. Results can affect both the earnings and news scores."],
  ["Headlines", "Headlines come from Google News, about 100 per search, and are scored by keyword rules that can miss context. Repeat coverage of one event is counted."],
  ["Earnings", "Figures are entered from each company's published results, linked on its page."],
  ["Prices", "Closing prices come from afx.kwayisi.org. Ratings are marked out of date after 4 days without a new price."],
  ["Coverage", "Debt, dividends and valuation are not included."],
];

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-x-10 gap-y-3 border-b border-rule py-10 md:grid-cols-[14rem_1fr]">
      <h2 className="text-2xl font-bold leading-tight">{title}</h2>
      <div className="min-w-0 max-w-3xl space-y-4">{children}</div>
    </section>
  );
}

function Step({ name, fact, working, score }: { name: string; fact: string; working: string; score: number | null }) {
  return (
    <div className="grid gap-x-8 gap-y-2 border-b border-rule py-5 last:border-0 md:grid-cols-[1.6fr_1fr] md:items-center">
      <div className="min-w-0">
        <h3 className="font-bold">{name}</h3>
        <p className="text-muted">{fact}</p>
        <p className="tabular-nums">{working}</p>
      </div>
      <ScoreTrack score={score} name={name} />
    </div>
  );
}

function Example({ c }: { c: CompanyRating }) {
  const sums = workedExample(c);
  const { rating: r, earnings: e, price: p } = c;
  if (!sums || !e || !p) return <p>The worked example is not available today.</p>;
  return (
    <>
      <p><Link href={`/company/${c.ticker}`} className="text-buy underline underline-offset-2">{c.company}</Link>, prices at {formatDate(p.trade_date)}.</p>
      <div className="rounded-lg bg-white px-5 sm:px-8">
        <Step name="Earnings" score={r.earnings} working={sums.earnings} fact={`${e.period}: change in ${e.revenue_label.toLowerCase()} and in profit after tax, in %`} />
        <Step name="Price" score={r.price} working={sums.price} fact="Change over 4 weeks, in %" />
        <Step name="News" score={r.news} working={sums.news} fact="Headlines from the last 90 days" />
        <div className="grid gap-x-8 gap-y-3 py-5 md:grid-cols-[1.6fr_1fr] md:items-center">
          <div className="min-w-0"><h3 className="text-xl font-bold">Average</h3><p className="tabular-nums">{sums.average}</p><p className="mt-1 text-xl font-bold">{labelText(r.label)} {formatScore(r.score)}</p></div>
          <div><ScoreTrack score={r.score} name="Average" large /><Zones /></div>
        </div>
      </div>
      <p className="text-sm text-muted">Figures are rounded. A wider loss counts as a fall in profit.</p>
    </>
  );
}

export default async function HowItWorks() {
  const example = await getRating(EXAMPLE).catch(() => null);
  return (
    <Shell
      band={
        <>
          <h1 className="mt-6 text-3xl font-bold leading-tight sm:text-[2.75rem]">How it works</h1>
          <p className="mt-3 max-w-2xl text-band-soft">Each company is scored on earnings, price and news. The rating is the average of the three scores.</p>
        </>
      }
    >
      <Section title="Scores">
        <p>Each score is capped between {"\u2212"}1 and +1.</p>
        <dl className="divide-y divide-rule border-y border-rule">
          {SCORES.map((s) => <div key={s.name} className="grid gap-x-6 gap-y-1 py-4 sm:grid-cols-[6rem_1fr]"><dt className="font-bold">{s.name}</dt><dd>{s.rule} <span className="text-muted">{s.full}</span></dd></div>)}
        </dl>
        <p>For banks, revenue means total operating income. For insurers, it means insurance revenue.</p>
      </Section>

      <Section title="Ratings">
        <p>BUY is +0.50 or above, SELL is {"\u2212"}0.50 or below, and HOLD is anything between.</p>
        <Zones />
        <ul className="list-disc space-y-2 pl-5">
          <li>Loss-making companies are never rated BUY.</li>
          <li>Companies without earnings or a 4-week price change are not rated.</li>
          <li>With no recent headlines, the rating averages earnings and price.</li>
        </ul>
      </Section>

      <Section title="Worked example">
        {example ? <Example c={example} /> : <p>The worked example is not available right now.</p>}
      </Section>

      <Section title="Agents">
        <p>Four agents run in sequence.</p>
        <ol className="list-decimal space-y-2 pl-5">
          {AGENTS.map(([name, job]) => <li key={name}><b>{name}</b> {job}</li>)}
        </ol>
        <p>Ratings come from the formula alone. The memo writer can also use Claude, Anthropic{"\u2019"}s AI model, to write a longer explanation if you enter your own API key on a company page. Keys are not saved.</p>
        <p>Figures in that explanation are filled in from SokoIQ{"\u2019"}s data. If the text adds its own figures, ratings or advice, the standard summary is shown.</p>
      </Section>

      <Section title="Updates">
        <p>Ratings update on weekdays after the market closes. Published ratings are not changed, so earnings corrections apply from the next trading day.</p>
        <p><Link href="/record" className="text-buy underline underline-offset-2">Rating history</Link></p>
      </Section>

      <Section title="Scope and assumptions">
        <dl className="space-y-4">
          {SCOPE.map(([name, detail]) => <div key={name}><dt className="font-bold">{name}</dt><dd>{detail}</dd></div>)}
        </dl>
      </Section>
    </Shell>
  );
}
