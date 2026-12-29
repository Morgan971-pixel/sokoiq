import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Shell } from "@/components/site/Shell";
import { formatDate, formatScore, getRatings, getRecord, labelText, RECORD_LIMIT, type Label, type RecordRow } from "@/lib/ratings";

export const metadata: Metadata = { title: "Rating record" };
export const dynamic = "force-dynamic";

const INK: Record<Label, string> = { BUY: "text-buy", HOLD: "text-hold", SELL: "text-sell", NO_RATING: "text-muted" };
const PART = "hidden px-3 py-3 text-right sm:table-cell";

function Filter({ companies, current }: { companies: { ticker: string; company: string }[]; current?: string }) {
  const options = [{ ticker: undefined, company: "All" }, ...companies];
  return (
    <nav aria-label="Filter by company" className="mt-8 flex flex-wrap gap-2">
      {options.map((o) => {
        const active = o.ticker === current;
        return (
          <Link
            key={o.ticker ?? "all"}
            href={o.ticker ? `/record?company=${o.ticker}` : "/record"}
            aria-current={active ? "page" : undefined}
            className={`rounded border px-3 py-1.5 text-sm ${active ? "border-buy bg-buy font-bold text-white" : "border-rule bg-white hover:border-buy"}`}
          >
            {o.company}
          </Link>
        );
      })}
    </nav>
  );
}

function RecordTable({ rows }: { rows: RecordRow[] }) {
  return (
    <table className="mt-6 w-full border-collapse tabular-nums">
      <caption className="sr-only">Saved ratings, newest first</caption>
      <thead className="border-b border-rule text-left text-sm text-muted">
        <tr>
          <th scope="col" className="py-2 pr-3 font-normal">Trade date</th>
          <th scope="col" className="px-3 py-2 font-normal">Company</th>
          <th scope="col" className={`${PART} font-normal`}>Price</th>
          <th scope="col" className={`${PART} font-normal`}>Earnings score</th>
          <th scope="col" className={`${PART} font-normal`}>Price score</th>
          <th scope="col" className={`${PART} font-normal`}>News score</th>
          <th scope="col" className="py-2 pl-3 text-right font-normal">Rating</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-rule border-b border-rule">
        {rows.map((r) => (
          <tr key={r.ticker + r.trade_date}>
            <td className="whitespace-nowrap py-3 pr-3 text-sm sm:text-base">{formatDate(r.trade_date)}</td>
            <th scope="row" className="px-3 py-3 text-left"><Link href={`/company/${r.ticker}`} className="hover:underline">{r.company}</Link></th>
            <td className={PART}>{r.kes === null ? "n/a" : `KES ${r.kes.toFixed(2)}`}</td>
            <td className={PART}>{formatScore(r.earnings)}</td>
            <td className={PART}>{formatScore(r.price)}</td>
            <td className={PART}>{formatScore(r.news)}</td>
            <td className="whitespace-nowrap py-3 pl-3 text-right font-bold"><span className={INK[r.label]}>{labelText(r.label)}</span>{r.score !== null && ` ${formatScore(r.score)}`}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default async function RecordPage({ searchParams }: { searchParams: Promise<{ company?: string | string[] }> }) {
  const { company } = await searchParams;
  const current = typeof company === "string" ? company.toUpperCase() : undefined;
  const loaded = await Promise.all([getRecord(current), getRatings()]).catch(() => null);
  if (loaded && loaded[0] === null) notFound();
  const rows = loaded?.[0] ?? [];
  return (
    <Shell
      band={
        <>
          <h1 className="mt-6 text-3xl font-bold leading-tight sm:text-[2.75rem]">Rating record</h1>
          <p className="mt-3 max-w-2xl text-band-soft">One rating per company for each trading day, kept exactly as it was first saved. Past ratings stay available for comparison with later performance.</p>
        </>
      }
    >
      {loaded ? (
        <>
          <Filter companies={loaded[1]} current={current} />
          {rows.length > 0 ? <RecordTable rows={rows} /> : <p className="mt-8">No ratings have been saved yet.</p>}
          {rows.length === RECORD_LIMIT && <p className="mt-4 text-sm text-muted">Showing the newest {RECORD_LIMIT}. Pick a company to go further back.</p>}
        </>
      ) : (
        <p className="mt-8">The ratings service did not answer. Please refresh in a minute.</p>
      )}
    </Shell>
  );
}
