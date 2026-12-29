export type Label = "BUY" | "HOLD" | "SELL" | "NO_RATING";

export interface CompanyRating {
  ticker: string;
  company: string;
  sector: string;
  rating: { label: Label; score: number | null; earnings: number | null; price: number | null; news: number | null; flags: string[] };
  earnings: {
    period: string;
    published: string;
    revenue_label: string;
    revenue_change: number;
    profit_change: number;
    profit_now: number;
    profit_prior: number;
    loss_making: boolean;
    source_type: "company" | "news";
    sources: { label: string; url: string }[];
    note: string;
  } | null;
  price: { kes: number | null; change_4w_pct: number | null; trade_date: string; source: string; url: string } | null;
  headlines: { text: string; source: string; url: string; published: string; score: number }[];
  summary: string;
  out_of_date: boolean;
}

/** The list leaves headlines out to stay small. */
export type RatingRow = Omit<CompanyRating, "headlines">;

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Null means the company has no saved rating. Any other failure throws. */
export async function getRating(ticker: string): Promise<CompanyRating | null> {
  const res = await fetch(`${API_BASE}/ratings/${encodeURIComponent(ticker)}`, { cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Ratings request failed: ${res.status}`);
  return res.json();
}

export async function getRatings(): Promise<RatingRow[]> {
  const res = await fetch(`${API_BASE}/ratings`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Ratings request failed: ${res.status}`);
  return res.json();
}

export interface RecordRow {
  ticker: string;
  company: string;
  trade_date: string;
  saved_at: string;
  label: Label;
  score: number | null;
  earnings: number | null;
  price: number | null;
  news: number | null;
  kes: number | null;
}

/** The server returns at most this many rows, newest first. */
export const RECORD_LIMIT = 500;

/** Null means the company is unknown or not published. */
export async function getRecord(ticker?: string): Promise<RecordRow[] | null> {
  const res = await fetch(`${API_BASE}/record${ticker ? `?ticker=${encodeURIComponent(ticker)}` : ""}`, { cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Record request failed: ${res.status}`);
  return res.json();
}

const signed = (x: number, digits: number) => {
  const text = Math.abs(x).toFixed(digits);
  return Number(text) === 0 ? text : `${x > 0 ? "+" : "\u2212"}${text}`;
};

/** Two decimals. Just under 0.50 it is cut to three, so a HOLD never looks like it reached 0.50. */
export function formatScore(x: number | null): string {
  if (x === null) return "n/a";
  const misleading = Math.abs(x) < 0.5 && Math.abs(x).toFixed(2) === "0.50";
  return misleading ? signed(Math.trunc(x * 1000) / 1000, 3) : signed(x, 2);
}

export const formatPct = (x: number | null) => (x === null ? "n/a" : `${signed(x, 1)}%`);

/** Losses are described in words, because a bare percentage would be ambiguous. */
export function profitFact(e: NonNullable<CompanyRating["earnings"]>): string {
  if (e.profit_now < 0 && e.profit_prior < 0) return `loss ${e.profit_change > 0 ? "narrowed" : "widened"} ${Math.abs(e.profit_change).toFixed(1)}%`;
  if (e.profit_now < 0) return "moved from profit to loss";
  if (e.profit_prior < 0) return "moved from loss to profit";
  return `profit ${formatPct(e.profit_change)}`;
}

export const formatDate = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export const labelText = (l: Label) => (l === "NO_RATING" ? "No rating" : l);

export const DISCLAIMER = "For information only. Not investment advice.";
