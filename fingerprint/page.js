"use strict";

const ADDED_FONTS = ["Roboto", "Open Sans", "Lato", "Montserrat", "Poppins", "Inter", "Fira Code", "JetBrains Mono",
  "Source Code Pro", "Cascadia Code", "Noto Serif Display", "Adobe Garamond Pro", "Myriad Pro", "Futura"];

async function code(bytes) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return [...digest.slice(0, 4)].map(byte => byte.toString(16).padStart(2, "0")).join("");
}

function canvas(width, height) {
  return Object.assign(document.createElement("canvas"), { width, height });
}

function drawing() {
  const pen = canvas(240, 60).getContext("2d");
  pen.fillStyle = "#f60";
  pen.fillRect(5, 5, 90, 40);
  pen.fillStyle = "#069";
  pen.font = "18px sans-serif";
  pen.fillText("Can you see me? \u{1F440}", 10, 30);
  // The dots themselves, not a picture file: a protection that only changes the file would not count.
  return code(pen.getImageData(0, 0, 240, 60).data);
}

function drawing3d() {
  const gl = canvas(64, 64).getContext("webgl", { preserveDrawingBuffer: true });
  const program = gl.createProgram();
  const parts = [
    [gl.VERTEX_SHADER, "attribute vec2 a; varying vec2 v; void main() { v = a; gl_Position = vec4(a, 0, 1); }"],
    [gl.FRAGMENT_SHADER, "precision mediump float; varying vec2 v; void main() { gl_FragColor = vec4(sin(v.x * 9.0) * 0.5 + 0.5, v.y * 0.5 + 0.5, 0.3, 1); }"],
  ];
  for (const [type, source] of parts) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  const dots = new Uint8Array(64 * 64 * 4);
  gl.readPixels(0, 0, 64, 64, gl.RGBA, gl.UNSIGNED_BYTE, dots);
  return code(dots);
}

function graphics() {
  const gl = canvas(1, 1).getContext("webgl");
  const detail = gl.getExtension("WEBGL_debug_renderer_info");
  return gl.getParameter(detail ? detail.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
}

function fonts() {
  const pen = canvas(1, 1).getContext("2d");
  const width = family => {
    pen.font = `40px ${family}`;
    return pen.measureText("mmmwwwlliQ@123").width;
  };
  // A font is there if it changes the width whichever font stands in for it.
  const found = ADDED_FONTS.filter(font => ["monospace", "serif"].every(
    other => width(`"${font}", ${other}`) !== width(other)));
  return found.join(", ") || "None found";
}

const READERS = {
  drawing, drawing3d, graphics, fonts,
  timezone: () => Intl.DateTimeFormat().resolvedOptions().timeZone,
  language: () => navigator.languages.join(", "),
  screen: () => `${screen.width} × ${screen.height}`,
  processor: () => String(navigator.hardwareConcurrency),
  system: () => navigator.userAgent,
};

async function readEverything() {
  const seen = {};
  for (const [key, read] of Object.entries(READERS)) {
    try {
      seen[key] = await read();
    } catch {
      seen[key] = "Not available";
    }
  }
  return seen;
}

function show(rows) {
  document.querySelector("#verdict").textContent = verdict(rows);
  for (const row of rows) {
    const line = document.querySelector("tbody").insertRow();
    line.dataset.key = row.key;
    const name = line.insertCell();
    name.append(row.name, Object.assign(document.createElement("small"), { textContent: row.why }));
    line.insertCell().textContent = row.first;
    line.insertCell().textContent = row.second;
    const result = line.insertCell();
    result.textContent = row.result;
    result.className = row.result === "Same" ? "plain" : row.result === "Not available" ? "" : "good";
  }
  document.querySelector("table").hidden = document.querySelector("#note").hidden = false;
  document.body.dataset.ready = "yes";
}

(async () => {
  const seen = await readEverything();
  if (location.hostname === "localhost") {
    // Hand the first site's readings to the second, the way trackers on two sites compare notes.
    location.replace(`http://127.0.0.1:${location.port}/#${encodeURIComponent(JSON.stringify(seen))}`);
  } else if (location.hash) {
    show(compare(JSON.parse(decodeURIComponent(location.hash.slice(1))), seen));
  } else {
    location.replace(`http://localhost:${location.port}/`);
  }
})();
