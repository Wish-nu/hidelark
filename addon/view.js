"use strict";
// Works out what a provider can read. No browser calls here, so it can be tested on its own.

function emptyPage(url) {
  return { url, main: null, hosts: {}, blocked: [] };
}

// One finished request, reduced to the facts that matter to an observer.
// `repeated` is the result of looking the same name up a second time, if that was needed.
function describeRequest(details, security, repeated) {
  const url = new URL(details.url);
  const proxy = details.proxyInfo && details.proxyInfo.type !== "direct";
  const encrypted = url.protocol === "https:" || url.protocol === "wss:";
  return {
    host: url.hostname,
    address: details.ip || "",
    encrypted,
    nameHidden: Boolean(encrypted && security && security.usedEch),
    lookupHidden: lookupHidden(security, repeated),
    proxy: Boolean(proxy),
    cached: Boolean(details.fromCache),
  };
}

// true, false, or null when Firefox does not know. Firefox 163 can say that a lookup over IPv6
// was not private when it was, so a "no" is only believed if a repeated lookup agrees.
function lookupHidden(security, repeated) {
  if (security && security.usedPrivateDns) return true;
  return repeated ? Boolean(repeated.isTRR) : null;
}

function addRequest(page, request, isMain) {
  if (isMain) page.main = request;
  if (request.cached) return; // nothing crossed the network
  const known = page.hosts[request.host];
  // A name that leaked once has leaked, whatever later connections do.
  page.hosts[request.host] = known ? {
    ...request,
    encrypted: known.encrypted && request.encrypted,
    nameHidden: known.nameHidden && request.nameHidden,
    lookupHidden: worstLookup(known.lookupHidden, request.lookupHidden),
    address: request.address || known.address,
  } : request;
}

function worstLookup(a, b) {
  if (a === false || b === false) return false;
  return a === null ? b : a;
}

function addBlocked(page, url) {
  const host = new URL(url).hostname;
  if (!page.blocked.includes(host)) page.blocked.push(host);
}

function isReadable(request) {
  return !request.proxy && !(request.encrypted && request.nameHidden && request.lookupHidden);
}

function summarise(page) {
  const hosts = Object.values(page.hosts);
  return {
    main: page.main,
    readable: hosts.filter(isReadable).map(h => h.host).sort(),
    hidden: hosts.filter(h => !isReadable(h)).map(h => h.host).sort(),
    blocked: [...page.blocked].sort(),
    proxy: hosts.some(h => h.proxy),
  };
}

// Everything the start page shows about the time since the browser opened, newest name first.
function overview(session) {
  const names = Object.values(session.hosts)
    .map(request => ({ host: request.host, readable: isReadable(request) })).reverse();
  return { names, blocked: [...session.blocked].sort() };
}

// The rows shown in the panel: a question, a plain answer, whether it leaks, and the reason.
function explain(summary) {
  const { main } = summary;
  if (main.proxy) {
    return [{ question: "This page", answer: "Hidden by your proxy or VPN", leaks: false,
      why: "Your provider sees only the connection to the proxy. Whoever runs the proxy sees the rest." }];
  }
  const site = main.host;
  return [
    main.lookupHidden === null
      ? { question: "The lookup", answer: "Not known", leaks: true,
          why: "Firefox could not say how it looked up this name. Reload the page to check again." }
      : main.lookupHidden
        ? { question: "The lookup", answer: "Hidden", leaks: false,
            why: `Before opening ${site}, the browser asked DNS, the internet's address book, for its address. The question was encrypted.` }
        : { question: "The lookup", answer: "Readable", leaks: true,
            why: `The browser asked DNS, the internet's address book, where ${site} is. The question was not encrypted.` },
    main.nameHidden
      ? { question: "Name in the connection", answer: "Hidden", leaks: false,
          why: "The first message of a secure connection normally names the site. This site supports Encrypted Client Hello, so a shared stand-in name was sent instead." }
      : { question: "Name in the connection", answer: "Readable", leaks: true,
          why: main.encrypted
            ? `The first message of the secure connection says ${site} in plain text. Only the site's owner can fix that, by turning on Encrypted Client Hello.`
            : `The page is not encrypted, so the name ${site} travels in plain text.` },
    main.encrypted
      ? { question: "The page itself", answer: "Hidden", leaks: false,
          why: "HTTPS encrypts what you read and type, and which page of the site you are on." }
      : { question: "The page itself", answer: "Readable", leaks: true,
          why: "This page uses plain HTTP. Your provider can read all of it, and could change it." },
    { question: "The server's address", answer: main.address || "Readable", leaks: true,
      why: "Every packet carries the address it is going to, like an envelope. Only Tor or a VPN hides it. Your provider also sees when you connect and how much data moves." },
  ];
}

if (typeof module !== "undefined") {
  module.exports = { emptyPage, describeRequest, addRequest, addBlocked, summarise, overview, explain };
}
