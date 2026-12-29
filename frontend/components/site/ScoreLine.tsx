import Link from "next/link";
import { formatScore, type Label, type RatingRow } from "@/lib/ratings";
import { placeLabels } from "@/lib/placeLabels";
import { Zones } from "./ScoreTrack";

const FILL: Record<Label, string> = { BUY: "bg-buy", HOLD: "bg-hold", SELL: "bg-sell", NO_RATING: "bg-muted" };
const LANE = 34;

/** Every rated company on one line from SELL to BUY. The list below carries the same facts as text. */
export function ScoreLine({ rows }: { rows: RatingRow[] }) {
  const placed = placeLabels(rows.flatMap((c) => (c.rating.score === null ? [] : [{ c, score: c.rating.score }])));
  const height = (Math.max(0, ...placed.map((p) => p.lane)) + 1) * LANE + 14;
  return (
    <section className="-mt-5 rounded-lg bg-white p-4 sm:p-7" aria-label="Scores from sell to buy">
      <div className="mx-2">
        <div className="relative" style={{ height }}>
          {placed.map(({ c, left, lane }) => (
            <span key={c.ticker} aria-hidden className="absolute bottom-0 w-px bg-[#8B9A93]" style={{ left: `${left}%`, height: (lane + 1) * LANE - 12 }} />
          ))}
          {placed.map(({ c, score, left, lane }) => (
            <Link
              key={c.ticker}
              href={`/company/${c.ticker}`}
              title={`${c.company} ${formatScore(score)}`}
              aria-label={`${c.company}, ${c.rating.label}, score ${formatScore(score)}`}
              data-score-label
              className={`absolute z-10 -translate-x-1/2 rounded px-1.5 py-0.5 text-xs font-bold text-white hover:underline sm:text-sm ${FILL[c.rating.label]}`}
              style={{ left: `${left}%`, bottom: (lane + 1) * LANE - 24 }}
            >
              {c.ticker}
            </Link>
          ))}
        </div>
        <Zones />
        <div className="mt-1 flex justify-between text-xs tabular-nums text-muted"><span>{"\u2212"}1.00</span><span>0</span><span>+1.00</span></div>
      </div>
    </section>
  );
}
