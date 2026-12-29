/** Widest ticker label plus a gap, as a share of the line on a 390 px phone. */
export const LABEL_WIDTH_PCT = 17;

/** A score from -1 to +1 as a percentage along the line. */
export const position = (score: number) => ((score + 1) / 2) * 100;

/** Gives each label the lowest lane where it clears its neighbour. Returned from left to right. */
export function placeLabels<T extends { score: number }>(items: T[]): (T & { left: number; lane: number })[] {
  const lastInLane: number[] = [];
  return [...items]
    .sort((a, b) => a.score - b.score)
    .map((item) => {
      const left = position(item.score);
      let lane = lastInLane.findIndex((last) => left - last >= LABEL_WIDTH_PCT);
      if (lane < 0) lane = lastInLane.length;
      lastInLane[lane] = left;
      return { ...item, left, lane };
    });
}
