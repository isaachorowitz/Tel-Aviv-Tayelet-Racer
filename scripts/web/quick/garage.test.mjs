import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const base = new URL("../../../site/public/quick/", import.meta.url);
const source = ["courses", "race", "game"]
  .map((file) => readFileSync(new URL(file + ".js", base), "utf8"))
  .join("\n");

// Exercise the actual picker callbacks, deep links and storage without a browser.
function garage(saved, search = "", { native = {}, navigator = {}, blocked = false, reduce = false } = {}) {
  const noop = () => {};
  const events = {};
  const listen = (name, fn) => { events[name] = fn; };
  const draws = [];
  const elements = {};
  class Classes extends Set {
    remove(name) { this.delete(name); }
  }
  const element = () => ({
    isConnected: true,
    classList: new Classes(),
    setPointerCapture: noop,
    click() { this.onclick(); },
    select() { this.selected = true; },
    children: [],
    append(el) { this.children.push(el); },
    replaceChildren() { this.children = []; },
    setAttribute(key, value) { this[key] = value; },
    removeAttribute(key) { delete this[key]; },
    querySelector(selector) {
      if (selector === "span") return this.span ??= element();
      if (selector === "input") return this.children.find((el) => el.tag === "input");
      return this.children.find((el) => el["aria-pressed"] === "true");
    },
    querySelectorAll() {
      return [...elements.sheet.children.filter((el) => el.tag === "button"),
        elements.primary, elements.secondary].filter((el) => !el.hidden);
    },
    focus() { document.activeElement = this; },
  });
  const document = {
    links: [],
    getElementById: (id) => elements[id] ??= elements.sheet?.children.find((el) => el.id === id) ??
      { ...element(), id },
    querySelector: element,
    querySelectorAll: () => Object.values(elements).filter((el) => el.classList.has("down")),
    createElement: (tag) => ({ ...element(), tag }),
    addEventListener: listen,
  };
  const window = { addEventListener: listen, matchMedia: () => ({ matches: reduce }), ...native };
  const localStorage = {
    getItem: () => saved,
    setItem: (_, value) => {
      if (blocked) throw Error("Storage denied");
      saved = value;
    },
  };
  const game = vm.runInNewContext(source + "\n({ poll, frame, race: () => r })", {
    document, window, localStorage, navigator, URLSearchParams, location: { search },
    draw: (_, r) => draws.push(r.z),
    devicePixelRatio: 1, innerWidth: 390, innerHeight: 844, requestAnimationFrame: noop,
  });
  return { ...game, elements, document, window, events, draws, stored: () => saved };
}

test("satire rides survive picker selection, reload, sharing and controller wraparound", () => {
  const { elements, document, stored, window, poll, race } = garage();
  for (let id = 16; id < 22; id++) {
    elements.ride.onclick();
    const option = elements.sheet.children[id];
    const face = option.children.find(child => child.tag === "img");
    option.onclick();
    assert.equal(race().ride, id);
    assert.equal(face.src, elements.portrait.src);
    assert.equal(elements.portrait.hidden, false);
    assert.match(elements.portrait.src, /^racers\/(eisenkot|netanyahu|bennett|liberman|golan|bengvir)\.webp$/);
    assert.ok(elements.ride["aria-label"].includes("satire"));
    assert.equal(garage(stored()).race().ride, id);
    assert.equal(garage(null, "?ride=" + id).race().ride, id);
    elements.ride.onclick();
    assert.equal(document.activeElement, elements.sheet.children[id]);
    elements.primary.onclick();
  }
  window.quickPad(0, 1 << 13);
  poll();
  assert.equal(race().ride, 0);
  assert.equal(elements.portrait.src, "racers/savta.webp");
  assert.equal(elements.portrait.hidden, false);
  elements.prevRide.onclick();
  assert.equal(race().ride, 21);
  elements.start.onclick();
  assert.equal(race().ride, 21);
  assert.equal(elements.hud.hidden, false);
});

function launch(game) {
  game.elements.start.click();
  for (let t = 100; t <= 2600; t += 100) game.frame(t);
  return game.race();
}

const pointer = (pointerId) => ({ pointerId, button: 0, preventDefault() {} });
const key = (code) => ({ code, preventDefault() {} });

test("steering can slide between arrows while drifting, cancel releases and pause freezes", () => {
  const game = garage();
  const { elements: el, frame, document, events, race } = game;
  const r = launch(game);
  r.v = 35;
  r.bots = [];
  r.x = -0.4;
  el.left.onpointerdown(pointer(1));
  frame(2650);
  assert.ok(r.steer < 0);
  document.elementFromPoint = () => el.right;
  el.left.onpointermove(pointer(1));
  el.drift.onpointerdown(pointer(2));
  for (let t = 2700; t <= 3150; t += 50) frame(t);
  assert.ok(r.steer > 0 && r.charge >= 0.36);
  el.drift.onpointerup(pointer(2));
  el.left.onpointercancel(pointer(1));
  frame(3200);
  assert.equal(r.drifts, 1);
  assert.ok(r.boost > 0 && !el.right.classList.has("down"));
  events.keydown(key("KeyA"));
  el.right.onpointerdown(pointer(3));
  events.blur();
  const time = r.time;
  frame(6000);
  assert.equal(el.title.textContent, "Paused");
  assert.equal(r.time, time);
  assert.ok(!el.right.classList.has("down"));
  events.keydown(key("KeyP"));
  frame(6100);
  assert.equal(r.time, time);
  frame(6200);
  assert.ok(r.time > time && Math.abs(r.steer) < 0.25);
  el.pause.click();
  el.sheet.children.find((child) => child.textContent === "Restart Race").click();
  assert.notEqual(race(), r);
  assert.equal(race().time, 0);
  assert.equal(game.stored(), undefined);
});

test("short native item presses and midair taps register between frames", () => {
  const game = garage(null, "?course=4");
  const { window, elements, frame } = game;
  const r = launch(game);
  r.item = 2;
  window.quickPad(0, 4);
  window.quickPad(0, 0);
  assert.ok(r.shield > 0 && r.item === null);
  r.z = r.launch + 1;
  r.air = 1 / r.span;
  elements.drift.onpointerdown(pointer(1));
  elements.drift.onpointerup(pointer(1));
  frame(2650);
  assert.ok(r.trick);
  window.quickPad(0, 512);
  window.quickPad(0, 0);
  assert.equal(elements.title.textContent, "Paused");
  window.quickPad(0, 1 << 12);
  window.quickPad(0, 1);
  assert.equal(game.race().time, 0);
  assert.equal(elements.hud.hidden, false);
});

test("invalid records are isolated, offline finishes persist once and share the selected race", async () => {
  const messages = [];
  const saved = JSON.stringify({ best: { 0: 32.1, 4: -1 }, xp: 82, finishes: 2, wins: 1 });
  const native = { quickSave: saved, webkit: { messageHandlers: { quick: {
    postMessage: (message) => messages.push(message),
  } } } };
  const game = garage(null, "?course=4&ride=13", { native });
  const { elements, frame, window } = game;
  assert.equal(elements.best.textContent, "No time yet");
  const r = launch(game);
  window.quickPause();
  window.quickLink("?course=3");
  elements.primary.click();
  for (let t = 2700; t <= 100000 && !r.done; t += 100) frame(t);
  assert.ok(r.done);
  frame(100100);
  assert.equal(messages.length, 1);
  const data = JSON.parse(messages[0].data);
  assert.equal(data.finishes, 3);
  assert.equal(data.best[0], 32.1);
  assert.equal(data.best[4], r.time);
  assert.ok(data.xp > 82);
  assert.match(garage(messages[0].data).elements.best.textContent, /^Best /);
  await elements.sheet.children.find((el) => el.id === "share").onclick();
  assert.match(messages[1].data, /phone demo.*quick\/\?course=4&ride=13$/);
  elements.primary.click();
  assert.equal(game.race().course, 4);
  assert.equal(game.race().time, 0);
});

test("blocked storage and sharing leave a reusable garage and a selectable offline link", async () => {
  const game = garage(null, "", { blocked: true, reduce: true });
  const { elements, frame, draws } = game;
  elements.nextCity.click();
  assert.equal(elements.wins.textContent, "Session only");
  frame(100);
  frame(200);
  assert.equal(draws.length, 1);
  for (let i = 0; i < 2; i++) {
    await elements.computer.onclick();
    const input = elements.sheet.children[0];
    assert.ok(input.selected && input.readOnly);
    assert.equal(input.value, "https://tayelet.ziplyne.agency/");
    elements.primary.click();
    assert.equal(elements.garage.hidden, false);
  }
});
