// Run after build.sh stage with WASM_STAGE pointing to the packaged Wasm folder.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { brotliDecompressSync } from "node:zlib";
import { runInNewContext } from "node:vm";

const root = process.env.WASM_STAGE || join(homedir(), "Library/Caches/tayelet-racer/web/out/Wasm");
function read(name) {
  const data = readFileSync(join(root, name));
  assert.deepEqual(brotliDecompressSync(readFileSync(join(root, name + ".br"))), data, name);
  return data.toString();
}

test("the packaged cover loads before first paint and retains its CSS on a cache hit", () => {
  const head = read("index.html").split("</head>")[0];
  const device = head.match(/<script data-racer-device>([\s\S]*?)<\/script>/);
  assert.ok(device && head.indexOf(device[0]) === head.indexOf("<script"), "check the device before boot");
  assert.equal(device[1], readFileSync(new URL("../../../site/public/device.js", import.meta.url), "utf8"));
  assert.match(head, /<link rel="stylesheet" href="shell\/cover\.css">/);
  assert.match(read("shell/cover.css"), /#drive-pad button/);
  assert.match(head, /<script defer src="shell\/audience\.js" data-full-game><\/script>/);
  assert.equal(read("shell/audience.js"), readFileSync(new URL("../../../site/public/quick/audience.js", import.meta.url), "utf8"));
  // Exercise the packaged service worker's actual MIME decisions without starting a browser.
  const classifier = read("sw.js").match(/function typeOf\(url\) \{[\s\S]*?\n\}/);
  assert.ok(classifier, "Inspect the new service worker cache API");
  const type = runInNewContext("(" + classifier[0] + ")");
  assert.equal(type("shell/cover.css"), "text/css");
  assert.equal(type("shell/touch.js"), "text/javascript");
  assert.equal(type("shell/rubik450.woff2"), "font/woff2");
  assert.equal(type("game.wasm"), "application/wasm");
});
