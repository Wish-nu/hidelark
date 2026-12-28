const test = require("node:test");
const assert = require("node:assert");
const view = require("../addon/view.js");

const request = (url, security, extra = {}) =>
  view.describeRequest({ url, ip: "203.0.113.1", ...extra }, security, { isTRR: false });
const all = { usedEch: true, usedPrivateDns: true };

function pageWith(...requests) {
  const page = view.emptyPage("https://a.test/");
  requests.forEach((r, i) => view.addRequest(page, r, i === 0));
  return view.summarise(page);
}

test("a name is hidden only when the lookup and the connection both hide it", () => {
  assert.deepEqual(pageWith(request("https://a.test/", all)).readable, []);
  assert.deepEqual(pageWith(request("https://a.test/", { usedEch: true })).readable, ["a.test"]);
  assert.deepEqual(pageWith(request("https://a.test/", { usedPrivateDns: true })).readable, ["a.test"]);
});

test("a repeated lookup corrects a wrong \"not private\"", () => {
  const details = { url: "https://a.test/", ip: "2001:db8::1" };
  const said = { usedPrivateDns: false };
  assert.equal(view.describeRequest(details, said, { isTRR: true }).lookupHidden, true);
  assert.equal(view.describeRequest(details, said, { isTRR: false }).lookupHidden, false);
  assert.equal(view.describeRequest(details, said, null).lookupHidden, null);
});

test("an unencrypted page is readable", () => {
  const summary = pageWith(request("http://a.test/", null));
  assert.deepEqual(summary.readable, ["a.test"]);
  assert.equal(view.explain(summary).find(row => row.question === "The page itself").answer, "Readable");
});

test("a name that leaked once stays leaked", () => {
  const summary = pageWith(request("https://a.test/", {}), request("https://a.test/x", all));
  assert.deepEqual(summary.readable, ["a.test"]);
});

test("a proxy hides the page from the provider", () => {
  const summary = pageWith(request("https://a.test/", {}, { proxyInfo: { type: "socks" } }));
  assert.deepEqual(summary.readable, []);
  assert.equal(view.explain(summary).length, 1);
});

test("files from the browser's own store cross no network", () => {
  const summary = pageWith(request("https://a.test/", all), request("https://b.test/", {}, { fromCache: true }));
  assert.deepEqual(summary.readable, []);
});

test("the server address is always reported as visible without a proxy", () => {
  const row = view.explain(pageWith(request("https://a.test/", all))).at(-1);
  assert.equal(row.answer, "203.0.113.1");
  assert.ok(row.leaks);
});

test("the start page lists each name once, newest first, and a leak is not forgotten", () => {
  const session = view.emptyPage("");
  view.addRequest(session, request("https://leaks.test/", null), false);
  view.addRequest(session, request("https://covered.test/", all), false);
  view.addRequest(session, request("https://leaks.test/", all), false);
  view.addBlocked(session, "https://tracker.test/a.js");
  view.addBlocked(session, "https://tracker.test/b.js");
  assert.deepEqual(view.overview(session), {
    names: [{ host: "covered.test", readable: false }, { host: "leaks.test", readable: true }],
    blocked: ["tracker.test"],
  });
});
