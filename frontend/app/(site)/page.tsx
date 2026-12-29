import type { Metadata } from "next";
import Link from "next/link";
import { ScoreLine } from "@/components/site/ScoreLine";
import { Shell } from "@/components/site/Shell";
import { formatDate, formatPct, formatScore, getRatings, labelText, type Label, type RatingRow } from "@/lib/ratings";

export const metadata: Metadata = { title: { absolute: "SokoIQ: Nairobi stock ratings" } };
export const dynamic = "force-dynamic";

const GROUPS: [Label, string][] = [["BUY", "text-buy"], ["HOLD", "text-hold"], ["SELL", "text-sell"], ["NO_RATING", "text-muted"]];
const COLUMNS = "grid grid-cols-[1fr_4.5rem_3.5rem] items-baseline gap-x-4 sm:grid-cols-[1fr_7rem_7rem_4rem]";

function missing(c: RatingRow) {
  const parts = [c.rating.flags.includes("missing_earnings") && "earnings", c.rating.flags.includes("missing_price") && "4-week price change"].filter(Boolean);
  return `Missing: ${parts.join(" and ")}`;
}

function Row({ c }: { c: RatingRow }) {
  const kes = c.price?.kes != null ? `KES ${c.price.kes.toFixed(2)}` : "n/a";
  return (
    <li>
      <Link href={`/company/${c.ticker}`} className={`${COLUMNS} py-3 tabular-nums hover:bg-white`}>
        <span>
          <b>{c.company}</b> <span className="text-sm text-muted">{c.ticker}</span>
          {c.price && <span className="block text-sm text-muted sm:hidden">{kes}</span>}
          {c.rating.label === "NO_RATING" && <span className="block text-sm text-muted">{missing(c)}</span>}
          {c.out_of_date && c.price && <span className="block text-sm font-semibold text-sell">Out of date: {formatDate(c.price.trade_date)}</span>}
        </span>
        <span className="hidden text-right sm:block">{kes}</span>
        <span className="text-right text-muted">{formatPct(c.price?.change_4w_pct ?? null)}</span>
        <b className="text-right">{formatScore(c.rating.score)}</b>
      </Link>
    </li>
  );
}

function RatingList({ rows }: { rows: RatingRow[] }) {
  const newest = rows.flatMap((c) => (c.price ? [c.price.trade_date] : [])).sort().at(-1);
  return (
    <>
      <div className="mt-9 grid gap-2 text-sm text-muted md:grid-cols-[9rem_1fr]" aria-hidden>
        <span className="hidden md:block" />
        <div className={COLUMNS}><span>Company</span><span className="hidden text-right sm:block">Price</span><span className="text-right">4 weeks</span><span className="text-right">Score</span></div>
      </div>
      {GROUPS.map(([label, ink]) => {
        const group = rows.filter((c) => c.rating.label === label).sort((a, b) => (b.rating.score ?? 0) - (a.rating.score ?? 0));
        return group.length > 0 && (
          <section key={label} className="mb-9 mt-2 grid gap-2 md:grid-cols-[9rem_1fr]">
            <h2 className={`text-2xl font-bold ${ink}`}>{labelText(label)}</h2>
            <ul className="divide-y divide-rule border-y border-rule">{group.map((c) => <Row key={c.ticker} c={c} />)}</ul>
          </section>
        );
      })}
      <p className="text-sm text-muted">{newest && `Latest prices: ${formatDate(newest)}. `}Percentages are 4-week price changes. BUY at +0.50 or above, SELL at {"\u2212"}0.50 or below.</p>
    </>
  );
}

export default async function Home() {
  const rows = await getRatings().catch(() => null);
  return (
    <Shell
      band={
        <>
          <h1 className="mt-6 max-w-3xl text-3xl font-bold leading-tight sm:text-[2.75rem]">Nairobi stocks on one line, from sell to buy.</h1>
          <p className="mt-3 max-w-2xl text-band-soft">Each score averages earnings, price and news with a fixed formula. Pick a company to see the sources.</p>
        </>
      }
    >
      {rows?.length ? (
        <>
          {rows.some((c) => c.rating.score !== null) && <ScoreLine rows={rows} />}
          <RatingList rows={rows} />
        </>
      ) : (
        <p className="mt-8">{rows ? "No ratings have been published yet." : "The ratings service did not answer. Please refresh in a minute."}</p>
      )}
    </Shell>
  );
}
