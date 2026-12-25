// mouse.mjs <url> <folder>: the pointer is never captured, and it shows wherever there is something to click. Works on the public build.
import { createRequire } from "node:module"; import { mkdirSync } from "node:fs";
const pw = createRequire(process.env.PW + "/x.js")(process.env.PW), [url, out] = process.argv.slice(2), bad = []; mkdirSync(out, { recursive: true });
const b = await pw.chromium.launch({ channel: "chrome", headless: true, args: ["--mute-audio"] }), p = await (await b.newContext({ viewport: { width: 1500, height: 844 } })).newPage(), wait = (ms) => p.waitForTimeout(ms);
p.on("pageerror", (e) => bad.push(String(e).slice(0, 200)));
await p.addInitScript(() => { window.locks = 0; const was = Element.prototype.requestPointerLock; Element.prototype.requestPointerLock = function (...a) { window.locks++; return was.apply(this, a); }; });
const is = async (name, shown) => { const s = await p.evaluate(() => ({ asked: window.locks, lock: !!document.pointerLockElement, cursor: getComputedStyle(document.querySelector("#canvas")).cursor })), good = !s.lock && !s.asked && (s.cursor !== "none") === shown; if (!good) bad.push(name); console.log(good ? "ok  " : "BAD ", name, JSON.stringify(s)); await p.screenshot({ path: `${out}/${name.replace(/\W+/g, "-")}.jpg`, type: "jpeg", quality: 82 }); };
const click = async (x, y) => { await p.mouse.move(x - 20, y - 8, { steps: 4 }); await p.mouse.click(x, y); };
try {
  await p.goto(url); await p.waitForFunction(() => document.querySelector("#cover")?.classList.contains("click"), null, { timeout: 300000 });
  await p.mouse.click(750, 422); await wait(4000); await is("menu", true);
  await click(1100, 300); await wait(1200); await is("menu after a click beside it", true);
  await click(1063, 716); await wait(12000); await is("driving", false);
  await p.mouse.move(700, 300, { steps: 5 }); await wait(400); await is("driving, mouse moved", true);
  await click(900, 400); await wait(3000); await is("driving after a click", false);
  await p.keyboard.press("p"); await wait(1200); await is("paused", true);
  await click(1100, 300); await wait(800); await is("paused, after a click beside it", true);
  await click(750, 234); await wait(3500); await is("Resume clicked", false);
  await p.keyboard.press("p"); await wait(1200); await is("paused again by key", true);
  await click(750, 555); await wait(5000); await is("Main Menu clicked", true);
} catch (e) { bad.push(String(e).slice(0, 300)); await p.screenshot({ path: out + "/failed.jpg" }).catch(() => {}); }
console.log(bad.length ? "FAILED " + bad.join(" | ") : "PASSED"); await b.close(); process.exit(bad.length ? 1 : 0);
