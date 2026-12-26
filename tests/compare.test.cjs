const test = require("node:test");
const assert = require("node:assert/strict");
const { rangeFor } = require("../src/p201/static/compare.js");

test("different source lengths and in points share only their common range", () => {
  const result = rangeFor(
    [
      { video: true, duration: 8, offset: 2 },
      { video: true, duration: 5, offset: 1.5 },
    ],
    4,
  );
  assert.equal(result.ready, true);
  assert.equal(result.duration, 3.5);
});

test("metadata is required before enabling playback", () => {
  assert.equal(
    rangeFor([{ video: true, duration: NaN, offset: 0 }], 4).ready,
    false,
  );
  assert.equal(
    rangeFor([{ video: true, duration: Infinity, offset: 0 }], 4).ready,
    false,
  );
});

test("invalid or exhausted in points are rejected", () => {
  for (const offset of [-1, NaN, Infinity, 5, 9]) {
    const result = rangeFor([{ video: true, duration: 5, offset }], 4);
    assert.equal(result.ready, false);
    assert.ok(result.error);
  }
});

test("image and video comparison follows the video; two stills have no playback", () => {
  assert.equal(
    rangeFor([{ video: false }, { video: true, duration: 5, offset: 1 }], 2)
      .duration,
    4,
  );
  assert.equal(rangeFor([{ video: false }, { video: false }], 2).stills, true);
});
