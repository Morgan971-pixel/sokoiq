import assert from "node:assert/strict";
import { test } from "node:test";
import type { CompanyRating } from "./ratings.ts";
import { workedExample } from "./workedExample.ts";

const company = (rating: Partial<CompanyRating["rating"]>, revenue: number, profit: number, price: number, headlines: number[]) =>
  ({
    rating: { label: "HOLD", score: 0, earnings: 0, price: 0, news: 0, flags: [], ...rating },
    earnings: { revenue_label: "Total income", revenue_change: revenue, profit_change: profit },
    price: { change_4w_pct: price },
    headlines: headlines.map((score) => ({ score })),
  }) as unknown as CompanyRating;

test("Kenya Airways, 28 Dec 2026: the working leads to the saved scores", () => {
  const kq = company({ score: -0.435384, earnings: -0.193152, price: -0.113, news: -1 }, 9.06, -32.2609, -1.13, [1, ...Array(18).fill(-1), 0]);
  assert.deepEqual(workedExample(kq), {
    earnings: "(9.06 \u2212 32.26) \u00f7 2 = \u221211.60, then \u221211.60 \u00f7 60 = \u22120.193",
    price: "\u22121.13 \u00f7 10 = \u22120.113",
    news: "1 positive, 18 negative: \u22121",
    average: "(\u22120.193 \u2212 0.113 \u2212 1.000) \u00f7 3 = \u22120.435",
  });
});

test("a score past the end of the line says it was limited", () => {
  const c = company({ score: 1, earnings: 1, price: 1, news: 1 }, 80, 100, 12, [1, 1, 1]);
  const w = workedExample(c);
  assert.match(w!.earnings, /= \+1\.500, limited to \+1$/);
  assert.match(w!.price, /= \+1\.200, limited to \+1$/);
});

test("too few headlines on either side score 0", () => {
  assert.equal(workedExample(company({ news: 0 }, 1, 1, 1, [1, 1, 0]))!.news, "2 positive, 0 negative, too few to count: 0");
  assert.equal(workedExample(company({ news: 0 }, 1, 1, 1, [1, 1, -1, -1]))!.news, "2 positive, 2 negative: 0");
});

test("no example without all three scores", () => {
  assert.equal(workedExample(company({ news: null }, 1, 1, 1, [])), null);
  assert.equal(workedExample({ ...company({}, 1, 1, 1, []), price: null }), null);
});
