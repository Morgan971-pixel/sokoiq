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
  { name: "Earnings", rule: "Take the change in revenue and the change in profit after tax, both against the same period a year earlier. Average the two, then divide by 60.", full: "An average change of 60% or more gives a full score." },
  { name: "Price", rule: "Take the change in the share price over 4 weeks and divide by 10.", full: "A move of 10% or more gives a full score." },
  { name: "News", rule: "Count the positive and negative headlines from the last 90 days. More positive gives +1 and more negative gives \u22121.", full: "A tie scores 0, and so does having fewer than 3 headlines that are positive or negative." },
];

const AGENTS = [
  ["Filing analyst", "reads the company's latest published results."],
  ["Market analyst", "reads the latest saved closing price and its 4-week change."],
  ["News analyst", "collects headlines that name the company and scores each one with fixed word rules."],
  ["Memo writer", "applies the formula and writes the summary."],
];

const SCOPE = [
  ["Weights", "The three scores count equally, and the 60% and 10% scales are design choices. They have not been backtested."],
  ["News", "News scores +1, 0 or \u22121, so it often decides whether a company crosses the BUY or SELL line. A strong profit report can raise both the earnings and news scores."],
  ["Headlines", "Fixed word rules score each headline and can miss context. Each outlet covering an event counts, and Google News returns about 100 headlines per search."],
  ["Earnings", "Figures come from each company's published results and are added after each release. Every company page links the document."],
  ["Prices", "Closing prices come from afx.kwayisi.org. If an update is missed, the last rating stays up with its date and is marked out of date after 4 days."],
  ["Coverage", "Ratings reflect earnings, price and news. Debt, dividends and valuation are outside their scope."],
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
  if (!sums || !e || !p) return <p>The example company is missing one of its three scores today. Any company page shows the same steps.</p>;
  return (
    <>
      <p>This is the saved rating for <Link href={`/company/${c.ticker}`} className="text-buy underline underline-offset-2">{c.company}</Link>, using prices from {formatDate(p.trade_date)}. You can check it on a calculator.</p>
      <div className="rounded-lg bg-white px-5 sm:px-8">
        <Step name="Earnings" score={r.earnings} working={sums.earnings} fact={`${e.period}: change in ${e.revenue_label.toLowerCase()} and in profit after tax, in %`} />
        <Step name="Price" score={r.price} working={sums.price} fact="Change over 4 weeks, in %" />
        <Step name="News" score={r.news} working={sums.news} fact="Headlines from the last 90 days" />
        <div className="grid gap-x-8 gap-y-3 py-5 md:grid-cols-[1.6fr_1fr] md:items-center">
          <div className="min-w-0"><h3 className="text-xl font-bold">Average</h3><p className="tabular-nums">{sums.average}</p><p className="mt-1 text-xl font-bold">{labelText(r.label)} {formatScore(r.score)}</p></div>
          <div><ScoreTrack score={r.score} name="Average" large /><Zones /></div>
        </div>
      </div>
      <p className="text-sm text-muted">Percentages are rounded to two decimals and scores to three. A growing loss counts as a fall in profit.</p>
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
          <p className="mt-3 max-w-2xl text-band-soft">SokoIQ scores a company on earnings, price and news, then averages the three. A fixed formula sets every rating, so the same inputs always give the same answer.</p>
        </>
      }
    >
      <Section title="The three scores">
        <p>Each score runs from {"\u2212"}1 to +1 and can go no further.</p>
        <dl className="divide-y divide-rule border-y border-rule">
          {SCORES.map((s) => <div key={s.name} className="grid gap-x-6 gap-y-1 py-4 sm:grid-cols-[6rem_1fr]"><dt className="font-bold">{s.name}</dt><dd>{s.rule} <span className="text-muted">{s.full}</span></dd></div>)}
        </dl>
        <p>For banks, revenue means total operating income. For insurers, it means insurance revenue.</p>
      </Section>

      <Section title="From score to rating">
        <p>The rating is the plain average of the three. BUY starts at +0.50 and SELL at {"\u2212"}0.50, with HOLD in between.</p>
        <Zones />
        <ul className="list-disc space-y-2 pl-5">
          <li>A company losing money is never rated BUY, whatever its score.</li>
          <li>If earnings or a 4-week price change is missing, the company gets no rating.</li>
          <li>If no recent headline names the company, the score averages earnings and price, and the page says so.</li>
        </ul>
      </Section>

      <Section title="A real example">
        {example ? <Example c={example} /> : <p>The example did not load. Please refresh in a minute.</p>}
      </Section>

      <Section title="Four agents, in order">
        <p>Each agent has one job and finishes before the next begins.</p>
        <ol className="list-decimal space-y-2 pl-5">
          {AGENTS.map(([name, job]) => <li key={name}><b>{name}</b> {job}</li>)}
        </ol>
        <p>The formula sets every rating. On any company page, the memo writer can also add a written explanation from Claude, Anthropic{"\u2019"}s AI model, using the visitor{"\u2019"}s own API key. The key is used for that run and is not saved.</p>
        <p>SokoIQ supplies the rating, every figure and every rise or fall, and Claude connects them in plain English. Text that adds its own figures, ratings or advice is replaced by the standard summary.</p>
      </Section>

      <Section title="The record">
        <p>Ratings update after the Nairobi market closes on weekdays. Each company gets one saved rating per trading day, and saved ratings are never edited. Corrections to earnings figures apply from the next trading day.</p>
        <p><Link href="/record" className="text-buy underline underline-offset-2">See the rating record</Link></p>
      </Section>

      <Section title="Scope and assumptions">
        <dl className="space-y-4">
          {SCOPE.map(([name, detail]) => <div key={name}><dt className="font-bold">{name}</dt><dd>{detail}</dd></div>)}
        </dl>
      </Section>
    </Shell>
  );
}
