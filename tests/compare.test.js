const test = require("node:test");
const assert = require("node:assert");
const { judge, compare, verdict } = require("../fingerprint/compare.js");

const seen = { drawing: "aa", drawing3d: "bb", graphics: "Intel HD", fonts: "Roboto", timezone: "UTC",
  language: "en", screen: "1 × 1", processor: "4", system: "Firefox" };

test("the same drawing on both sites is reported as a match", () => {
  const rows = compare(seen, seen);
  assert.ok(rows.every(row => row.result === "Same"));
  assert.match(verdict(rows), /it is the same browser/);
});

test("different drawings cannot be matched, but the rest is still called out", () => {
  const rows = compare(seen, { ...seen, drawing: "cc", drawing3d: "dd" });
  assert.equal(rows.find(row => row.key === "drawing").result, "Differs");
  assert.match(verdict(rows), /still be combined/);
});

test("one matching drawing is enough to be recognised", () => {
  assert.match(verdict(compare(seen, { ...seen, drawing: "cc" })), /it is the same browser/);
});

test("standard answers count as hidden, real ones do not", () => {
  assert.equal(judge("graphics", "Mozilla", "Mozilla"), "Hidden");
  assert.equal(judge("graphics", "GeForce RTX", "GeForce RTX"), "Same");
  assert.equal(judge("fonts", "None found", "None found"), "Hidden");
});

test("a blocked reading is never called hidden or the same", () => {
  assert.equal(judge("graphics", "Not available", "Not available"), "Not available");
  assert.equal(judge("drawing", undefined, "aa"), "Not available");
  const none = "Not available";
  const rows = compare({ ...seen, drawing: none, drawing3d: none }, { ...seen, drawing: none, drawing3d: none });
  assert.match(verdict(rows), /nothing to compare/);
});
