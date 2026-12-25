// Offline browser and native bridge fakes. No network, device or browser required.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";

const source = readFileSync(new URL("../public/quick/audience.js", import.meta.url), "utf8");
const one = { players: 1, now: 1, capped: false, next: 60 };
const settle = () => new Promise(resolve => setImmediate(resolve));
function page(mode, replies = [], storage = new Map(), search = "") {
  let clock = 0, serial = 0;
  const timers = new Map(), listeners = {}, calls = [];
  const label = { isConnected: true, dataset: {} }, hud = { hidden: true };
  const quick = ["quick", "ios", "android"].includes(mode);
  const elements = { audience: label, garage: quick, hud };
  const listen = (key, fn) => { listeners[key] = fn; };
  const document = { body:{ dataset:{} }, currentScript: { hasAttribute: key => mode === "full" && key === "data-full-game" },
    getElementById: key => elements[key], addEventListener: listen };
  const window = { addEventListener: listen };
  if (mode === "ios") window.webkit = { messageHandlers: { quick: { postMessage: msg => calls.push(msg) } } };
  if (mode === "android") window.QuickAndroid = { audience: (nonce, state) => calls.push({ nonce, state }) };
  runInNewContext(source, {
    window, document, crypto, URLSearchParams, AbortController,
    location: { hostname: "tayelet.ziplyne.agency", search },
    localStorage: { getItem: key => storage.get(key), setItem: (key, val) => storage.set(key, val) },
    Date: { now: () => clock },
    setTimeout(fn, ms) { timers.set(++serial, { fn, at: clock + ms }); return serial; },
    clearTimeout: id => timers.delete(id),
    async fetch(url, options) {
      calls.push({ url, body: options.body && JSON.parse(options.body) });
      const reply = replies.shift();
      if (reply === "hang") return new Promise((_, reject) => options.signal.addEventListener("abort", reject));
      return { ok: !!reply, json: () => reply };
    },
  });
  async function advance(ms) {
    await settle();
    const end = clock + ms;
    while (timers.size) {
      const [id, timer] = [...timers].sort((a,b) => a[1].at - b[1].at)[0];
      if (timer.at > end) break;
      timers.delete(id);
      clock = timer.at;
      timer.fn();
      await settle();
    }
    clock = end;
  }
  return { calls, label, window, document, listeners, advance, hud };
}

test("visitors only read totals, including zero, one and a capped lower bound", async () => {
  const store = new Map();
  const p = page("visitor", [{ players:0, now:0, capped:false }, one, { ...one, players:2000000, capped:true }, null], store);
  await p.advance(0);
  assert.equal(p.label.textContent, "0 players all time · 0 online");
  await p.advance(60000);
  assert.equal(p.label.textContent, "1 player all time · 1 online");
  await p.advance(60000);
  assert.equal(p.label.textContent, "2,000,000+ players all time · 1 online");
  await p.advance(60000);
  assert.equal(p.label.textContent, "2,000,000+ players all time · Last known");
  assert.deepEqual(p.calls.map(c => c.url), Array(4).fill("/api/audience"));
  assert.equal(store.size, 0);
});

test("the full game takes over from loading once, and Quick reuses its saved ID", async () => {
  const store = new Map(), seed = "a".repeat(32);
  const p = page("full", [one, one, one, one], store);
  const beat = e => p.window.tayeletBeat({ id:seed, s:"race", e });
  beat("open");
  await p.advance(0);
  assert.deepEqual(p.calls.map(c => c.url), ["/api/audience", "/api/beat"]);
  assert.deepEqual(p.calls[1].body, { id:seed, os:"web", e:"open", s:"race" });
  beat("start");
  await p.advance(4999);
  assert.equal(p.calls.length, 2);
  await p.advance(1);
  assert.equal(p.calls[2].body.e, "start");
  beat("");
  await p.advance(60000);
  assert.equal(p.calls.length, 4);
  assert.equal(p.calls[3].body.e, "");
  const q = page("quick", [one], store);
  assert.equal(q.calls[0].body.id, seed);
  assert.equal(q.window.tayeletPlayer("b".repeat(32)), seed);
  assert.equal(store.size, 1);
});

test("an ended or failed engine returns to read-only refreshes", async () => {
  for (const cover of ["ended", "failed"]) {
    const p = page("full", [one, one, one]);
    p.window.tayeletBeat({ id:"c".repeat(32), s:"menu", e:"open" });
    await p.advance(0);
    p.document.body.dataset.cover = cover;
    await p.advance(60000);
    assert.deepEqual(p.calls.map(c => c.url), ["/api/audience", "/api/beat", "/api/audience"]);
  }
});

test("Quick first also shares its ID with Wasm and nocount never registers a player", async () => {
  const store = new Map(), q = page("quick", [one], store);
  const p = page("full", [one, one], store);
  p.window.tayeletBeat({ id:"b".repeat(32), s:"menu", e:"open" });
  await p.advance(0);
  assert.match(q.calls[0].body.id, /^[a-f0-9]{32}$/);
  assert.equal(p.calls[1].body.id, q.calls[0].body.id);
  for (const mode of ["full", "quick"]) {
    const quiet = page(mode, [one], new Map(), "?nocount=1");
    quiet.window.tayeletBeat?.({ id:"b".repeat(32), s:"menu", e:"open" });
    await quiet.advance(0);
    assert.deepEqual(quiet.calls.map(c => c.url), ["/api/audience"]);
  }
});

test("timeouts, malformed counts, server delays and hidden pages bound requests", async () => {
  const p = page("quick", ["hang", { now:0, next:3600 }, { ...one, next:300 }, one]);
  p.listeners.pageshow();
  await p.advance(10000);
  assert.equal(p.label.textContent, "Player count unavailable");
  await p.advance(119999);
  assert.equal(p.calls.length, 1);
  await p.advance(1);
  assert.equal(p.label.textContent, "Player count unavailable");
  await p.advance(3599999);
  assert.equal(p.calls.length, 2);
  await p.advance(1);
  assert.equal(p.label.dataset.state, "ready");
  p.document.hidden = true;
  p.listeners.visibilitychange();
  await p.advance(400000);
  assert.equal(p.calls.length, 3);
  p.document.hidden = false;
  p.listeners.visibilitychange();
  p.listeners.pageshow();
  assert.equal(p.calls.length, 4);
});

for (const os of ["ios", "android"]) test(os + " uses only its matching native reply and ignores a late response", async () => {
  const p = page(os);
  const nonce = call => os === "ios" ? call.data : call.nonce;
  assert.equal(p.calls[0].state, "menu");
  if (os === "ios") assert.equal(p.calls[0].type, "audience");
  p.window.quickAudience("unrelated", one);
  await p.advance(10000);
  assert.equal(p.label.dataset.state, "stale");
  p.hud.hidden = false;
  await p.advance(120000);
  assert.equal(p.calls[1].state, "race");
  p.window.quickAudience(nonce(p.calls[0]), { ...one, players:999 });
  p.window.quickAudience(nonce(p.calls[1]), one);
  await p.advance(0);
  assert.equal(p.label.textContent, "1 player all time · 1 online");
  assert.equal(p.calls.length, 2);
});
