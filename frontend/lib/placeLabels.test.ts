import assert from "node:assert/strict";
import { test } from "node:test";
import { LABEL_WIDTH_PCT, placeLabels, position } from "./placeLabels.ts";

const overlaps = (scores: number[]) => {
  const placed = placeLabels(scores.map((score, i) => ({ id: String(i), score })));
  return placed.some((a) => placed.some((b) => a.id < b.id && a.lane === b.lane && Math.abs(a.left - b.left) < LABEL_WIDTH_PCT));
};

test("scores map to the right point on the line", () => {
  assert.deepEqual([-1, -0.5, 0, 0.5, 1].map(position), [0, 25, 50, 75, 100]);
});

test("ten equal scores never share a lane", () => {
  const placed = placeLabels(Array.from({ length: 10 }, (_, i) => ({ id: String(i), score: 0.2 })));
  assert.equal(new Set(placed.map((p) => p.lane)).size, 10);
});

test("labels in one lane never overlap, whatever the scores", () => {
  let seed = 7;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let n = 0; n < 2000; n++) assert.equal(overlaps(Array.from({ length: 10 }, () => random() * 2 - 1)), false);
});

test("well separated scores stay in the lowest lane", () => {
  assert.deepEqual(placeLabels([{ id: "a", score: -0.8 }, { id: "b", score: 0 }, { id: "c", score: 0.8 }]).map((p) => p.lane), [0, 0, 0]);
});
