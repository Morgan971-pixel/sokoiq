import type { CompanyRating } from "./ratings";

type Rating = CompanyRating["rating"];

export const AGENTS = [
  ["filing_analyst", "Filing analyst"],
  ["market_analyst", "Market analyst"],
  ["news_analyst", "News analyst"],
  ["memo_writer", "Memo writer"],
] as const;

export interface LiveResult {
  rating: Rating;
  saved: (Pick<Rating, "label" | "score" | "earnings" | "news"> & { trade_date: string }) | null;
  explanation: { text: string; source: "ai" | "standard"; note: string };
}

export type LiveEvent =
  | { type: "step"; data: { agent: string; status: "running" | "done"; message: string } }
  | { type: "result"; data: LiveResult }
  | { type: "error"; data: { message: string } };

/** What differs from the saved rating. A live run always uses the saved price, so that cannot differ. */
export function whatChanged({ rating: r, saved }: Pick<LiveResult, "rating" | "saved">): string {
  const parts = [saved?.earnings !== r.earnings && "the earnings figures", saved?.news !== r.news && "the headlines"].filter(Boolean);
  return parts.length ? `Since then, ${parts.join(" and ")} changed.` : "";
}

const REFUSED: Record<number, string> = {
  4400: "That key or workspace ID does not look right. Check it and try again.",
  4429: "Too many runs just now. Please try again in 10 minutes.",
};

const WS_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/^http/, "ws");

/** Opens one private run. The key travels in the first message, so it never appears in a web address or log. */
export function startRun(ticker: string, options: { apiKey: string; workspaceId: string }, onEvent: (e: LiveEvent) => void): WebSocket {
  const ws = new WebSocket(`${WS_BASE}/ws/run/${encodeURIComponent(ticker)}`);
  let finished = false;
  ws.onopen = () => ws.send(JSON.stringify({ api_key: options.apiKey.trim() || null, workspace_id: options.workspaceId.trim() || null }));
  ws.onmessage = (m) => {
    const event: LiveEvent = JSON.parse(m.data);
    if (event.type !== "step") finished = true;
    onEvent(event);
  };
  ws.onclose = (e) => {
    if (finished) return;
    const message = REFUSED[e.code] ?? "The ratings service did not answer. Please try again in a minute.";
    onEvent({ type: "error", data: { message } });
  };
  return ws;
}
