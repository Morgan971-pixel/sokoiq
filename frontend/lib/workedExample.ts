import type { CompanyRating } from "./ratings";

const MINUS = "\u2212";
const size = (x: number, digits: number) => Math.abs(x).toFixed(digits);
const signed = (x: number, digits: number) => `${x < 0 ? MINUS : "+"}${size(x, digits)}`;
const leading = (x: number, digits: number) => `${x < 0 ? MINUS : ""}${size(x, digits)}`;
const next = (x: number, digits: number) => ` ${x < 0 ? MINUS : "+"} ${size(x, digits)}`;

const limited = (raw: number) => `${signed(raw, 3)}${Math.abs(raw) > 1 ? `, limited to ${raw < 0 ? MINUS : "+"}1` : ""}`;

/** The sums behind one saved rating, as text a reader can check on a calculator. Null unless all three scores exist. */
export function workedExample(c: CompanyRating) {
  const { rating: r, earnings: e, price: p } = c;
  if (!e || p?.change_4w_pct == null || r.score === null || r.earnings === null || r.price === null || r.news === null) return null;
  const mean = (e.revenue_change + e.profit_change) / 2;
  const up = c.headlines.filter((h) => h.score > 0).length;
  const down = c.headlines.filter((h) => h.score < 0).length;
  const tooFew = r.news === 0 && up !== down;
  return {
    earnings: `(${leading(e.revenue_change, 2)}${next(e.profit_change, 2)}) \u00f7 2 = ${leading(mean, 2)}, then ${leading(mean, 2)} \u00f7 60 = ${limited(mean / 60)}`,
    price: `${leading(p.change_4w_pct, 2)} \u00f7 10 = ${limited(p.change_4w_pct / 10)}`,
    news: `${up} positive, ${down} negative${tooFew ? ", too few to count" : ""}: ${r.news === 0 ? "0" : `${r.news > 0 ? "+" : MINUS}1`}`,
    average: `(${leading(r.earnings, 3)}${next(r.price, 3)}${next(r.news, 3)}) \u00f7 3 = ${signed(r.score, 3)}`,
  };
}
