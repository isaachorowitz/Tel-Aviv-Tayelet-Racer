// node --test scripts/web/test/touch.test.mjs
// Exercise the actual shell listeners without a GPU, Unreal build, network or device.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { play } from "../../../site/src/play.ts";

const script = file => readFileSync(new URL("../project/Build/Wasm/Template/" + file, import.meta.url), "utf8");
class Element extends EventTarget {
  hidden = false;
  style = {};
  dataset = {};
  children = [];
  classes = new Set();
  classList = { toggle: (key, on) => on ? this.classes.add(key) : this.classes.delete(key), contains: key => this.classes.has(key) };
  append(...nodes) { this.children.push(...nodes); }
  prepend(...nodes) { this.children.unshift(...nodes); }
  setAttribute(key, value) { this[key] = value; }
  removeAttribute(key) { delete this[key]; }
  setPointerCapture(id) { this.captured = id; }
  get firstChild() { return this.children[0]; }
  set innerHTML(value) { this.append(new Element()); }
  fire(type, values = {}) { this.dispatchEvent(Object.assign(new Event(type, { cancelable: true }), values)); }
}
function browser() {
  const window = new Element(), document = new Element();
  Object.assign(document, { body: new Element(), head: new Element(), documentElement: new Element(), createElement: () => new Element() });
  document.body.dataset.cover = "lifted";
  return { window, document, matchMedia: () => ({ matches: true }) };
}
function drive() {
  const context = browser(), { window, document } = context;
  runInNewContext(script("shell/touch.js"), context);
  const pad = document.body.firstChild, read = (active = true, items = true) => window.tayeletTouch(active, items);
  const key = name => pad.children.find(button => button.className === name);
  const press = (name, pointerId, type = "pointerdown", clientY = 100) => key(name).fire(type, { pointerId, button: 0, clientY });
  assert.equal(read(), 256);
  return { window, document, pad, key, read, press };
}

test("independent fingers, shared buttons, quick taps and one-shot actions", () => {
  const { read, press, key } = drive();
  press("gas", 1); press("left", 2); press("drift", 3); press("item", 4); press("item", 4, "pointerup");
  assert.equal(read(), 256 | 4 | 1 | 16 | 32);
  assert.equal(read(), 256 | 4 | 1 | 16);
  press("gas", 5); press("gas", 1, "pointercancel");
  assert.equal(read(), 256 | 4 | 1 | 16);
  assert.equal(key("gas").classes.has("down"), true);
  press("gas", 5, "lostpointercapture"); press("reset", 6); press("pause", 7);
  assert.equal(read(), 256 | 1 | 16 | 64 | 128);
  assert.equal(read(), 256 | 1 | 16);
  press("item", 8); press("item", 8, "pointercancel");
  assert.equal(read(), 256 | 1 | 16);
});

test("capability controls entry and sharing keeps the invitation on the landing page", async () => {
  const source = readFileSync(new URL("../../../site/public/app.js", import.meta.url), "utf8");
  for (const capable of [true, false]) {
    const { document, matchMedia } = browser();
    const play = new Element(), join = new Element(), needs = new Element(), watch = new Element();
    let share, shared;
    join.href = "/play/?room=12345";
    needs.before = node => { share = node; };
    needs.replaceChildren = node => { needs.children = [node]; };
    play.querySelector = selector => selector === ".needs" ? needs : join;
    watch.querySelector = () => new Element();
    document.documentElement.dataset.room = "12345";
    document.querySelectorAll = selector => selector === ".way.play" ? [play] : [];
    document.getElementById = id => id === "watch" ? watch : new Element();
    document.hidden = true; // No player-count request.
    const navigator = { gpu: capable ? { requestAdapter: () => {} } : undefined, share: async ({ url }) => { shared = url; } };
    runInNewContext(source, { document, matchMedia, navigator, setInterval: () => {} });
    if (capable) {
      assert.equal(join.href, "/play/?room=12345");
      assert.ok(share);
    } else {
      assert.equal(join.href, "/r/12345");
      assert.match(needs.firstChild.textContent, /WebGPU/);
    }
    (share || join).fire("click");
    assert.equal(shared, "https://tayelet.ziplyne.agency/r/12345");
  }
});

test("two thumbs can drift and reverse steering without dropping the throttle", () => {
  const { read, press, key, document } = drive();
  press("gas", 1); press("left", 2);
  document.elementFromPoint = () => key("right");
  press("left", 2, "pointermove"); press("gas", 1, "pointermove", 55);
  assert.equal(read(), 256 | 2 | 4 | 16);
  press("gas", 1, "pointermove", 95);
  assert.equal(read(), 256 | 2 | 4);
  press("left", 2, "pointerup"); press("gas", 1, "pointerup"); press("brake", 3);
  assert.equal(read(), 256 | 8);
});

test("menu, cover, backgrounding and lost focus clear holds and queued actions", () => {
  const { read, press, window, document, pad, key } = drive();
  for (const event of ["blur", "pagehide", "orientationchange", "visibilitychange", "ue-error"]) {
    press("gas", 1); press("item", 2);
    (event === "visibilitychange" ? document : window).fire(event);
    assert.equal(read(), 256, event);
  }
  press("gas", 3); press("pause", 4);
  assert.equal(read(false), 0);
  assert.equal(pad.hidden, true);
  assert.equal(read(true, false), 256);
  assert.equal(key("item").hidden, true);
  press("item", 5);
  assert.equal(read(true, false), 256);
  document.body.dataset.cover = "failed";
  assert.equal(read(), 0);
  assert.equal(pad.hidden, true);
});

test("touch and Safari requests reach the same isolated loader with the room intact", async () => {
  const env = { PLAY: "fixture", FILES: { get: async key => ({ body: key, size: key.length, httpEtag: '"fixture"' }) } };
  for (const agent of ["iPhone Mobile Safari/605", "Android Mobile", "Macintosh Safari/605", "Chrome/143"]) {
    const request = path => new Request("https://example.org" + path, { headers: { "User-Agent": agent } });
    const redirect = await play(request("/play?room=12345"), env);
    assert.equal(redirect.headers.get("Location"), "https://example.org/play/?room=12345");
    const page = await play(request("/play/?room=12345"), env);
    assert.equal(page.headers.get("Cross-Origin-Embedder-Policy"), "require-corp");
    assert.equal(page.headers.get("Cross-Origin-Opener-Policy"), "same-origin");
    assert.equal(await page.text(), "web/fixture/index.html");
  }
});

test("stalled downloads offer retry, recover on progress and share the original invitation", async () => {
  const context = browser(), { window, document } = context;
  const nodes = new Map(), get = name => {
    if (!nodes.has(name)) nodes.set(name, new Element());
    return nodes.get(name);
  };
  const timers = new Map();
  let time = 0, retries = 0, copied;
  const requests = [];
  Object.assign(context, {
    URL, URLSearchParams, performance: { now: () => time },
    navigator: { clipboard: { writeText: async url => { copied = url; } } },
    location: { search: "?room=12345&nocount=1", href: "https://example.org/play/?room=12345&nocount=1", reload: () => retries++ },
    setInterval: (fn, ms) => { timers.set(ms, fn); return ms; }, clearInterval: ms => timers.delete(ms),
    setTimeout: () => {}, fetch: async url => { requests.push(url); return { ok: false }; }
  });
  Object.assign(document, { getElementById: get, querySelector: get, querySelectorAll: () => [get("words"), get("left")] });
  get("reload").parentElement = new Element();
  get("#shell .keys").replaceWith = () => {};
  get("#shell .load").append(new Element());
  document.body.dataset.cover = "loading";
  window.ueBootDownload = { bytes: 15e6, total: 60e6, netBytes: 15e6, since: 0 };
  runInNewContext(script("wasm-strings.js"), context);
  const tick = timers.get(250), slow = get("#shell .wait").firstChild;
  assert.deepEqual(requests, ["/api/rooms/12345?v=2"]);
  for (let i = 0; i < 40; ++i) timers.get(20000)?.();
  assert.equal(requests.length, 30);
  assert.equal(timers.has(20000), false);
  tick();
  assert.equal(get("#shell .load")["aria-valuenow"], 25);
  assert.equal(slow.hidden, true);
  time = 21000; tick();
  assert.equal(slow.hidden, false);
  slow.firstChild.onclick();
  assert.equal(retries, 1);
  slow.children[1].fire("click");
  assert.equal(copied, "https://example.org/r/12345");
  window.ueBootDownload.bytes = 30e6; tick();
  assert.equal(slow.hidden, true);
  assert.equal(get("#shell .load")["aria-valuenow"], 50);
  let ready = false;
  window.ue = { gameReady: () => { ready = true; } };
  window.fire("ue-ready");
  window.ueBootDownload.bytes = 60e6;
  const start = timers.get(100);
  start(); time += 1000; start();
  assert.equal(ready, false, "touch-first devices must not enter a race without controls");
  window.tayeletTouch = () => 0;
  start(); time += 1000; start();
  assert.equal(ready, true);
  document.body.dataset.cover = "click"; tick();
  assert.equal(get("words").textContent, "Tap to Play");
  assert.equal(get("left").textContent, "");
  assert.equal(slow.hidden, true);
  document.body.dataset.cover = "failed"; tick();
  assert.equal(timers.has(250), false);
  get("reload").parentElement.children[1].fire("click");
  assert.equal(copied, "https://example.org/r/12345");
});
