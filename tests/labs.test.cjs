const test = require("node:test");
const assert = require("node:assert/strict");
const { rank, classify } = require("../site_builder/static/labs.js");

test("length normalization changes the leader and uses the displayed token counts", () => {
  assert.deepEqual(
    rank(0).map((d) => d.id),
    ["repeated", "concise", "partial"],
  );
  assert.equal(rank(0)[0].score, 4);
  assert.equal(rank(1)[0].id, "concise");
  assert.equal(rank(1)[0].score, 2 / 6);
  assert.deepEqual(rank(0), rank(0));
});

test("threshold baseline gives 60% precision and 75% recall", () => {
  const r = classify(0.5);
  assert.deepEqual([r.tp, r.fp, r.fn, r.tn], [3, 2, 1, 2]);
  assert.equal(r.precision, 0.6);
  assert.equal(r.recall, 0.75);
  assert.equal(r.rows.find((r) => r.id === "C").outcome, "fp");
  assert.equal(r.rows.find((r) => r.id === "F").outcome, "fn");
});

test("extreme thresholds do not misrepresent undefined precision", () => {
  assert.equal(classify(1).precision, null);
  assert.equal(classify(1).recall, 0);
  assert.equal(classify(0).precision, 0.5);
  assert.equal(classify(0).recall, 1);
  assert.equal(classify(0.49).rows.find((r) => r.id === "F").accepted, true);
});

test("invalid and out-of-range controls give finite deterministic results", () => {
  assert.deepEqual(rank(-5), rank(0));
  assert.deepEqual(rank(9), rank(1));
  assert.deepEqual(classify(NaN), classify(0));
  for (let i = 0; i <= 10; i++) {
    assert.ok(rank(i / 10).every((r) => Number.isFinite(r.score)));
    const r = classify(i / 10);
    assert.equal(r.tp + r.fp + r.fn + r.tn, 8);
  }
});
