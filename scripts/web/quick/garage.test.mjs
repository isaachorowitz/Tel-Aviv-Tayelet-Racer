import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const base = new URL("../../../site/public/quick/", import.meta.url);
const source = ["courses", "race", "game"]
  .map((file) => readFileSync(new URL(file + ".js", base), "utf8"))
  .join("\n");

// Exercise the actual picker callbacks, deep links and storage without a browser.
function garage(saved, search = "") {
  const noop = () => {};
  const elements = {};
  const element = () => ({
    children: [],
    append(el) { this.children.push(el); },
    replaceChildren() { this.children = []; },
    setAttribute(key, value) { this[key] = value; },
    removeAttribute(key) { delete this[key]; },
    querySelector() { return this.children.find((el) => el["aria-pressed"] === "true"); },
    focus() { document.activeElement = this; },
  });
  const document = {
    links: [],
    getElementById: (id) => elements[id] ??= element(),
    querySelector: element,
    querySelectorAll: () => [],
    createElement: element,
    addEventListener: noop,
  };
  const window = { addEventListener: noop };
  const localStorage = { getItem: () => saved, setItem: (_, value) => { saved = value; } };
  const game = vm.runInNewContext(source + "\n({ poll, race: () => r })", {
    document, window, localStorage, URLSearchParams, location: { search },
    devicePixelRatio: 1, innerWidth: 390, innerHeight: 844, requestAnimationFrame: noop,
  });
  return { ...game, elements, document, window, stored: () => saved };
}

test("satire rides survive picker selection, reload, sharing and controller wraparound", () => {
  const { elements, document, stored, window, poll, race } = garage();
  for (let id = 16; id < 22; id++) {
    elements.ride.onclick();
    const option = elements.sheet.children[id];
    option.onclick();
    assert.equal(race().ride, id);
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
