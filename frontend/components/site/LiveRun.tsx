"use client";

import { useEffect, useRef, useState } from "react";
import { AGENTS, startRun, whatChanged, type LiveResult } from "@/lib/liveRun";
import { formatDate, formatScore, labelText } from "@/lib/ratings";

type Steps = Record<string, { status: "running" | "done"; message: string }>;

const FIELD = "mt-1 w-full rounded border border-[#8B9A93] bg-white px-3 py-2";

function compare(result: LiveResult) {
  const { rating: r, saved } = result;
  if (!saved) return "Nothing has been saved for this company yet.";
  const when = formatDate(saved.trade_date);
  if (saved.score === r.score) return `The same as the saved rating from ${when}.`;
  return `The saved rating from ${when} is ${labelText(saved.label)} ${formatScore(saved.score)}. ${whatChanged(result)}`;
}

export function LiveRun({ ticker }: { ticker: string }) {
  const [steps, setSteps] = useState<Steps>({});
  const [result, setResult] = useState<LiveResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [workspaceId, setWorkspaceId] = useState("");
  const socket = useRef<WebSocket | null>(null);

  const stop = () => {
    if (socket.current) socket.current.onclose = socket.current.onmessage = null;
    socket.current?.close();
  };
  useEffect(() => stop, []);

  const run = () => {
    stop();
    setSteps({});
    setResult(null);
    setError(null);
    setRunning(true);
    socket.current = startRun(ticker, { apiKey, workspaceId }, (e) => {
      if (e.type === "step") return setSteps((s) => ({ ...s, [e.data.agent]: e.data }));
      setRunning(false);
      if (e.type === "result") setResult(e.data);
      else setError(e.data.message);
    });
  };

  return (
    <section id="live-run">
      <h2 className="mb-2 text-2xl font-bold">Watch the agents work</h2>
      <p className="mb-4">Four agents run in order, each doing one part of the rating. This uses the saved price and recent headlines, and is not added to the record.</p>
      <form onSubmit={(e) => { e.preventDefault(); run(); }}>
        <button type="submit" disabled={running} className="rounded bg-buy px-5 py-2.5 font-bold text-white hover:bg-band disabled:bg-muted">
          {running ? "Running" : result || error ? "Run again" : "Run the four agents"}
        </button>
        <details className="mt-4">
          <summary className="cursor-pointer py-1 font-semibold text-buy">Add a written explanation with your Anthropic key</summary>
          <label className="mt-2 block max-w-md text-sm">
            Anthropic API key
            <input type="password" autoComplete="off" spellCheck={false} maxLength={300} placeholder="sk-ant-..." value={apiKey} onChange={(e) => setApiKey(e.target.value)} className={FIELD} />
          </label>
          <label className="mt-3 block max-w-md text-sm">
            Workspace ID, only if your key needs one
            <input type="text" autoComplete="off" spellCheck={false} maxLength={100} placeholder="wrkspc_..." value={workspaceId} onChange={(e) => setWorkspaceId(e.target.value)} className={FIELD} />
          </label>
          <p className="mt-2 max-w-md text-sm text-muted">Your key passes through the SokoIQ server to Anthropic for this one run. It is never saved or logged, and it disappears when you leave the page. Anthropic bills your account.</p>
        </details>
      </form>

      <div aria-live="polite">
        {(running || Object.keys(steps).length > 0) && (
          <ol className="mt-5 divide-y divide-rule border-y border-rule">
            {AGENTS.map(([id, name]) => {
              const s = steps[id];
              return (
                <li key={id} className="py-3">
                  <div className="flex justify-between gap-4"><b>{name}</b><span className="text-sm text-muted">{!s ? "Waiting" : s.status === "running" ? "Working" : "Done"}</span></div>
                  {s && <p className="break-words text-sm">{s.message}</p>}
                </li>
              );
            })}
          </ol>
        )}
        {error && <p className="mt-4 font-semibold text-sell">{error}</p>}
        {result && (
          <div className="mt-5 rounded-lg bg-white p-5">
            <p className="text-xl font-bold">{labelText(result.rating.label)}{result.rating.score !== null && ` ${formatScore(result.rating.score)}`}</p>
            <p className="text-sm text-muted">{compare(result)}</p>
            <p className="mt-3 break-words">{result.explanation.text}</p>
            {result.explanation.note && <p className="mt-3 text-sm text-muted">{result.explanation.note}</p>}
          </div>
        )}
      </div>
    </section>
  );
}
