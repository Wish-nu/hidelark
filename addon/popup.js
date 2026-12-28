"use strict";

function put(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function show(view) {
  document.getElementById("site").textContent = view.main.host;
  const leaked = view.readable.includes(view.main.host);
  document.getElementById("verdict").textContent = leaked
    ? "Your provider can tell that you visited this site."
    : view.proxy ? "Your provider sees only your proxy or VPN."
    : "Your provider cannot read this site's name, but it can see the server's address.";
  for (const row of view.rows) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.append(put("span", row.question), put("strong", row.answer, row.leaks ? "leaks" : "fine"));
    details.append(summary, put("p", row.why));
    document.getElementById("rows").append(details);
  }
  const others = [...view.readable.map(name => [name, true]), ...view.hidden.map(name => [name, false])]
    .filter(([name]) => name !== view.main.host);
  for (const [name, leaks] of others) {
    const item = put("li", "");
    item.append(put("span", name), put("strong", leaks ? "Readable" : "Hidden", leaks ? "leaks" : "fine"));
    document.getElementById("names").append(item);
  }
  document.getElementById("others").hidden = others.length === 0;
  for (const name of view.blocked) document.getElementById("blocked").append(put("li", name));
  document.getElementById("trackers").hidden = view.blocked.length === 0;
}

async function start() {
  // The lab opens this page in a tab of its own and names the site to describe.
  const site = new URLSearchParams(location.search).get("site");
  const [tab] = await browser.tabs.query(
    site ? { url: `*://${site}/*` } : { active: true, currentWindow: true });
  const view = tab && await browser.runtime.sendMessage({ tabId: tab.id });
  // After the Back button the notes can be about another page. Ask for a reload then.
  if (view && tab.url && new URL(tab.url).hostname === view.main.host) show(view);
  else document.getElementById("verdict").textContent = "Open or reload a web page, then click here again.";
  document.body.dataset.ready = "yes";
}

start();
