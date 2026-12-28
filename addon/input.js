"use strict";
// Decides what typed text means. No browser calls here, so it can be tested on its own.

// The web address someone typed, or null if it reads like a search.
function typedAddress(text) {
  const typed = text.trim();
  if (!typed || /\s/.test(typed)) return null;
  const hasScheme = /^https?:\/\//i.test(typed);
  let url;
  try {
    url = new URL(hasScheme ? typed : `https://${typed}`);
  } catch (error) {
    return null;
  }
  if (hasScheme) return url.href;
  // "wikipedia.org" is an address. "3.14", "name@example.org" and "node.js:" are not.
  const looksLikeSite = /^([\p{L}\p{N}-]+\.)+(\p{L}{2,}|xn--[a-z0-9-]+)(:\d+)?([/?#]|$)/iu.test(typed);
  const isServer = /^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?([/?#]|$)/i.test(typed);
  return looksLikeSite || isServer ? url.href : null;
}

// "https://www.wikipedia.org/" becomes "Wikipedia", as a first suggestion for a name.
function suggestedName(address) {
  const name = new URL(address).hostname.replace(/^www\./, "").split(".")[0];
  return name.charAt(0).toUpperCase() + name.slice(1);
}

if (typeof module !== "undefined") {
  module.exports = { typedAddress, suggestedName };
}
