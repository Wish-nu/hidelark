"use strict";
// Notes are kept in memory only, one per open tab, and are gone when the tab closes.
const pages = new Map();
// The start page's list: every site name since the browser opened. Also in memory only.
let session = emptyPage("");
const everything = { urls: ["<all_urls>"] };

function pageFor(details) {
  return pages.get(details.tabId);
}

browser.webRequest.onBeforeRequest.addListener(details => {
  if (details.tabId >= 0 && details.type === "main_frame") {
    pages.set(details.tabId, emptyPage(details.url));
  }
}, everything);

// Look the name up once more and see whether Firefox does it privately. The provider learns
// nothing new: the browser has just asked for the same name, in the same way.
async function askAgain(host) {
  try {
    return await browser.dns.resolve(host);
  } catch (error) {
    return null;
  }
}

browser.webRequest.onHeadersReceived.addListener(async details => {
  const page = pageFor(details);
  if (!page) return;
  let security = null;
  try {
    security = await browser.webRequest.getSecurityInfo(details.requestId, {});
  } catch (error) {
    // Unencrypted requests have no security details.
  }
  let repeated = null;
  // Behind a proxy the proxy does the lookup, so asking from here would be a new leak.
  const proxy = details.proxyInfo && details.proxyInfo.type !== "direct";
  if (!proxy && !(security && security.usedPrivateDns)) {
    repeated = await askAgain(new URL(details.url).hostname);
  }
  const request = describeRequest(details, security, repeated);
  addRequest(page, request, details.type === "main_frame");
  addRequest(session, request, false);
  showCount(details.tabId, page);
}, everything, ["blocking"]);

browser.webRequest.onErrorOccurred.addListener(details => {
  const page = pageFor(details);
  if (page && /TRACKING|SOCIALTRACKING|FINGERPRINTING|CRYPTOMINING|EMAILTRACKING/.test(details.error)) {
    addBlocked(page, details.url);
    addBlocked(session, details.url);
  }
}, everything);

browser.tabs.onRemoved.addListener(tabId => pages.delete(tabId));

function showCount(tabId, page) {
  const count = summarise(page).readable.length;
  // The tab may have closed in the meantime, which is fine.
  const ignore = () => {};
  browser.browserAction.setBadgeText({ tabId, text: String(count) }).catch(ignore);
  browser.browserAction.setBadgeBackgroundColor({ tabId, color: count ? "#a3341f" : "#25633f" }).catch(ignore);
}

browser.runtime.onMessage.addListener(message => {
  if (message.forget) session = emptyPage("");
  if (message.session || message.forget) return Promise.resolve(overview(session));
  const page = pages.get(message.tabId);
  if (!page || !page.main) return Promise.resolve(null);
  const summary = summarise(page);
  return Promise.resolve({ ...summary, rows: explain(summary) });
});

// Put the name on every window, so the taskbar tells it apart from an ordinary Firefox.
const nameWindow = ({ id }) => browser.windows.update(id, { titlePreface: "Hidelark: " }).catch(() => {});
browser.windows.onCreated.addListener(nameWindow);
browser.windows.getAll().then(all => all.forEach(nameWindow));

// Firefox opens its own home page before it has read a new or updated add-on, so replace that once.
browser.runtime.onInstalled.addListener(async () => {
  for (const tab of await browser.tabs.query({ active: true })) {
    if (/^about:(home|newtab|blank|welcome)$/.test(tab.url)) {
      browser.tabs.update(tab.id, { url: "start.html", loadReplace: true }).catch(() => {});
    }
  }
});
