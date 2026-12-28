"use strict";

// Every line of the check: what it is, in plain words, and what its values mean.
const ITEMS = [
  { key: "drawing", name: "Hidden drawing", why: "A site draws text you never see. Each computer draws it slightly differently." },
  { key: "drawing3d", name: "Hidden 3D drawing", why: "The same trick, drawn by the graphics card." },
  { key: "graphics", name: "Graphics card", why: "The make and model of the card." },
  { key: "fonts", name: "Extra fonts", why: "Fonts that you or your programs added." },
  { key: "timezone", name: "Time zone", why: "Shows roughly where you are." },
  { key: "language", name: "Languages", why: "The languages your browser asks for." },
  { key: "screen", name: "Screen size", why: "Width and height of the screen." },
  { key: "processor", name: "Processor cores", why: "How many tasks the computer can run at once." },
  { key: "system", name: "Browser and system", why: "Firefox version and operating system." },
];

/** Does this line help two sites agree that you are the same person? */
function judge(key, first, second) {
  if (!first || !second || first === "Not available" || second === "Not available") return "Not available";
  if (first !== second) return "Differs";
  if (key === "graphics" && /^Mozilla\b/.test(first)) return "Hidden";
  if (key === "fonts" && first === "None found") return "Hidden";
  return "Same";
}

function compare(first, second) {
  return ITEMS.map(item => ({ ...item, first: first[item.key], second: second[item.key],
    result: judge(item.key, first[item.key], second[item.key]) }));
}

function verdict(rows) {
  const drawings = rows.filter(row => row.key.startsWith("drawing"));
  if (drawings.some(row => row.result === "Same")) {
    return "Two sites can match your hidden drawings, so they can tell it is the same browser.";
  }
  if (drawings.every(row => row.result === "Not available")) return "This browser did not let the sites draw, so there is nothing to compare.";
  return "Two sites got different hidden drawings, so they cannot use those to match you. The lines marked “Same” can still be combined.";
}

if (typeof module !== "undefined") module.exports = { ITEMS, judge, compare, verdict };
