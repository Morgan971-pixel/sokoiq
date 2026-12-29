import { position } from "@/lib/placeLabels";
import { formatScore } from "@/lib/ratings";

/** A bar from zero to the score on a line running from -1 to +1. */
export function ScoreTrack({ score, name, large }: { score: number | null; name: string; large?: boolean }) {
  const tone = score !== null && score < 0 ? "bg-sell" : "bg-buy";
  return (
    <div className="relative h-8" role="img" aria-label={`${name} score ${formatScore(score)} on a line from \u22121 to +1`}>
      <div className="absolute inset-x-0 top-1/2 h-px bg-[#9CABA4]" />
      <div className="absolute left-1/2 top-1 h-6 w-px bg-[#5C6C64]" />
      {score !== null && (
        <>
          <div className={`absolute top-1/2 h-2 -translate-y-1/2 ${tone}`} style={{ left: score < 0 ? `${position(score)}%` : "50%", width: `${Math.abs(score) * 50}%` }} />
          <div className={`absolute top-1/2 -translate-x-1/2 -translate-y-1/2 ${large ? "h-7 w-3" : "h-5 w-1.5"} ${tone}`} style={{ left: `${position(score)}%` }} />
        </>
      )}
    </div>
  );
}

export function Zones() {
  return (
    <div className="flex h-7 text-xs font-semibold leading-7">
      <div className="w-1/4 bg-sell-soft px-2 text-[#7E1B2A]">SELL</div>
      <div className="w-1/2 bg-hold-soft text-center text-[#34424A]">HOLD</div>
      <div className="w-1/4 bg-buy-soft px-2 text-right text-band">BUY</div>
    </div>
  );
}
