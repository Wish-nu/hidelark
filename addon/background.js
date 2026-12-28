"use strict";
// Notes are kept in memory only, one per open tab, and are gone when the tab closes.
const pages = new Map();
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
  addRequest(page, describeRequest(details, security, repeated), details.type === "main_frame");
  showCount(details.tabId, page);
}, everything, ["blocking"]);

browser.webRequest.onErrorOccurred.addListener(details => {
  const page = pageFor(details);
  if (page && /TRACKING|SOCIALTRACKING|FINGERPRINTING|CRYPTOMINING|EMAILTRACKING/.test(details.error)) {
    addBlocked(page, details.url);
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
  const page = pages.get(message.tabId);
  if (!page || !page.main) return Promise.resolve(null);
  const summary = summarise(page);
  return Promise.resolve({ ...summary, rows: explain(summary) });
});
