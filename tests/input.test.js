const test = require("node:test");
const assert = require("node:assert");
const { typedAddress, suggestedName } = require("../addon/input.js");

test("addresses open directly, over an encrypted connection unless http was typed", () => {
  assert.equal(typedAddress("wikipedia.org"), "https://wikipedia.org/");
  assert.equal(typedAddress(" en.wikipedia.org/wiki/DNS?a=1 "), "https://en.wikipedia.org/wiki/DNS?a=1");
  assert.equal(typedAddress("http://plain.test/a"), "http://plain.test/a");
  assert.equal(typedAddress("localhost:8000"), "https://localhost:8000/");
  assert.equal(typedAddress("203.0.113.5"), "https://203.0.113.5/");
  assert.equal(typedAddress("bücher.de"), "https://xn--bcher-kva.de/");
});

test("everything else is a search", () => {
  for (const text of ["", "wikipedia", "what is dns", "3.14", "name@example.org", "site: example.org",
    "http://", "C++", "why?", "javascript:alert(1)", "file:///etc/passwd", "about:config"]) {
    assert.equal(typedAddress(text), null, text);
  }
});

test("a name is suggested from the address", () => {
  assert.equal(suggestedName("https://www.wikipedia.org/"), "Wikipedia");
});
