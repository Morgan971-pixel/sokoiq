import assert from "node:assert/strict";
import { test } from "node:test";
import { whatChanged } from "./liveRun.ts";
import { formatScore } from "./ratings.ts";

const now = { label: "HOLD" as const, score: -0.27, earnings: 0.29, price: -0.11, news: -1, flags: [] };
const saved = (earnings: number, news: number | null) => ({ label: "HOLD" as const, score: -0.44, earnings, news, trade_date: "2026-12-28" });

test("a live run names what actually changed", () => {
  assert.equal(whatChanged({ rating: now, saved: saved(-0.19, -1) }), "Since then, the earnings figures changed.");
  assert.equal(whatChanged({ rating: now, saved: saved(0.29, 0) }), "Since then, the headlines changed.");
  assert.equal(whatChanged({ rating: now, saved: saved(-0.19, null) }), "Since then, the earnings figures and the headlines changed.");
});

test("a score under the threshold never looks like it reached it", () => {
  assert.deepEqual([0.499667, -0.499667, 0.4999999, 0.5, 0.496, 0, null].map(formatScore), ["+0.499", "\u22120.499", "+0.499", "+0.50", "+0.496", "0.00", "n/a"]);
});
