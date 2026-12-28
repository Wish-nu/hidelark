"use strict";
const $ = id => document.getElementById(id);
const FIRST_NAMES = 24;
// Kept in this profile on this computer. The list of names is never saved, only these choices.
const saved = { sites: [], engine: "", namesHidden: false };
let showAll = false;
let removing = false;
let view = { names: [], blocked: [] };

const save = () => browser.storage.local.set(saved);
const some = (count, one, many) => `${count} ${count === 1 ? one : many}`;

function complain(message) {
  $("problem").textContent = message;
  $("problem").hidden = !message;
}

async function showEngines() {
  const engines = await browser.search.get();
  // An engine chosen earlier may have been removed from Firefox since.
  const current = engines.find(engine => engine.name === saved.engine) || engines.find(engine => engine.isDefault);
  for (const { name } of engines) $("engine").append(new Option(name, name, false, name === current?.name));
}

$("engine").addEventListener("change", () => { saved.engine = $("engine").value; save(); });

$("search").addEventListener("submit", async event => {
  event.preventDefault();
  const text = $("query").value.trim();
  if (!text) return;
  const address = typedAddress(text);
  if (address) {
    location.href = address;
    return;
  }
  const { id } = await browser.tabs.getCurrent();
  try {
    await browser.search.search({ query: text, engine: $("engine").value || undefined, tabId: id });
  } catch (error) {
    complain("That search did not start. Pick another search engine and try again.");
  }
});

function showSites() {
  $("sites").replaceChildren(...saved.sites.map((site, index) => {
    const item = document.createElement("li");
    const link = document.createElement(removing ? "button" : "a");
    link.textContent = site.name;
    if (removing) {
      link.setAttribute("aria-label", `Remove ${site.name}`);
      link.addEventListener("click", () => {
        saved.sites.splice(index, 1);
        removing = removing && saved.sites.length > 0;
        save();
        showSites();
      });
    } else {
      link.href = site.address;
    }
    item.append(link);
    return item;
  }));
  $("edit").hidden = saved.sites.length === 0;
  $("edit").textContent = removing ? "Done removing" : "Remove sites";
  $("edit").setAttribute("aria-pressed", removing);
}

$("edit").addEventListener("click", () => { removing = !removing; showSites(); });

function openForm(open) {
  $("new-site").hidden = !open;
  $("add").hidden = open;
  $("new-site").reset();
  complain("");
  (open ? $("address") : $("add")).focus();
}

$("add").addEventListener("click", () => openForm(true));
$("cancel").addEventListener("click", () => openForm(false));
$("new-site").addEventListener("submit", event => {
  event.preventDefault();
  const address = typedAddress($("address").value);
  if (!address) {
    complain("That is not a web address. Type it like wikipedia.org.");
    $("address").focus();
    return;
  }
  saved.sites.push({ address, name: $("name").value.trim() || suggestedName(address) });
  save();
  openForm(false);
  showSites();
});

// The picture is copied into this profile, so nothing is downloaded and the original can be moved.
let pictureAddress = "";
function showPicture(picture) {
  URL.revokeObjectURL(pictureAddress);
  pictureAddress = picture ? URL.createObjectURL(picture) : "";
  document.body.style.backgroundImage = picture ? `url("${pictureAddress}")` : "";
  document.body.classList.toggle("pictured", Boolean(picture));
  $("choose").textContent = picture ? "Change picture" : "Choose a picture";
  $("plain").hidden = !picture;
}

$("choose").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async () => {
  const [picture] = $("file").files;
  $("file").value = ""; // so that picking the same file again still counts as a change
  if (!picture) return;
  try {
    (await createImageBitmap(picture)).close();
  } catch (error) {
    complain("Firefox cannot open that picture. Choose a JPG, PNG or WebP file.");
    return;
  }
  try {
    await browser.storage.local.set({ picture });
  } catch (error) {
    complain("The picture could not be saved. Check that the disk has free space.");
    return;
  }
  complain("");
  showPicture(picture);
});
$("plain").addEventListener("click", async () => {
  await browser.storage.local.remove("picture");
  showPicture(null);
  $("choose").focus();
});

function showNames() {
  const { names, blocked } = view;
  const readable = names.filter(name => name.readable).length;
  const covered = names.length - readable;
  $("count").textContent = names.length === 0
    ? "Your provider has read no site names from this browser yet."
    : `Your provider could read ${some(readable, "site name", "site names")}. ${covered} stayed hidden.`;
  $("blocked").textContent = blocked.length ? `${some(blocked.length, "tracker was", "trackers were")} blocked.` : "";
  $("blocked").title = blocked.join("\n");
  const shown = saved.namesHidden ? [] : showAll ? names : names.slice(0, FIRST_NAMES);
  $("names").replaceChildren(...shown.map(({ host, readable: open }) => {
    const item = document.createElement("li");
    item.textContent = host;
    if (!open) {
      item.className = "covered";
      item.setAttribute("aria-label", `${host}, hidden from your provider`);
    }
    return item;
  }));
  $("controls").hidden = names.length === 0;
  $("more").hidden = saved.namesHidden || names.length <= FIRST_NAMES;
  $("more").textContent = showAll ? "Show fewer" : `Show all ${names.length}`;
  $("toggle").textContent = saved.namesHidden ? "Show the names" : "Hide the names";
  $("note").textContent = names.length === 0
    ? "Open a site and come back. The names of the sites it contacts appear here, and the ones your provider cannot read are covered."
    : "Counts every site your pages contacted since the browser opened. Point at a covered name to read it. Your provider can always see server addresses. The list is never saved.";
}

$("more").addEventListener("click", () => { showAll = !showAll; showNames(); });
$("toggle").addEventListener("click", () => { saved.namesHidden = !saved.namesHidden; save(); showNames(); });
$("forget").addEventListener("click", () => refresh({ forget: true }));

async function refresh(message = { session: true }) {
  view = await browser.runtime.sendMessage(message);
  showNames();
}

document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
// The Back button can bring this page back exactly as it was left.
addEventListener("pageshow", event => { if (event.persisted) refresh(); });

async function start() {
  Object.assign(saved, await browser.storage.local.get(saved));
  showSites();
  showPicture((await browser.storage.local.get("picture")).picture);
  await Promise.all([showEngines(), refresh()]);
  document.body.dataset.ready = "yes";
}

start();
