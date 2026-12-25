// friends.mjs <game address> <room server or -> <folder> [course]: two hidden browser pages race in one room the way people do, with the mouse and keys only, so it works on the public build.
// With MATCH=1 they are strangers: the first presses Race Online and drives off, and the second presses it when that race is well under way.
// Otherwise the first makes the room. The second types its number, on a French keyboard. Both then drive the course by what their own game tells the room. "-" is for the live site, where game and rooms share an address.
import { createRequire } from "node:module"; import { mkdirSync, readFileSync } from "node:fs"; import http from "node:http"; import net from "node:net";
const pw = createRequire(process.env.PW + "/x.js")(process.env.PW), [game, rooms, out, course = "boardwalk"] = process.argv.slice(2), W = 1280, H = 720, wait = (ms) => new Promise((r) => setTimeout(r, ms)); mkdirSync(out, { recursive: true });
let home = game, front;
if (rooms !== "-") { // One address for both, as on the real site: the pages come from the build, /api from the room server.
  const to = (path) => new URL(path.startsWith("/api/") ? rooms : game);
  front = http.createServer((q, r) => { const at = to(q.url), up = http.request({ host: at.hostname, port: at.port, path: q.url, method: q.method, headers: { ...q.headers, ...(q.headers.origin && { origin: at.origin }) } }, (a) => { r.writeHead(a.statusCode, a.headers); a.pipe(r); }); up.on("error", () => r.destroy()); q.pipe(up); });
  front.on("upgrade", (q, s, head) => { const at = to(q.url), up = net.connect(at.port, at.hostname, () => { up.write(`${q.method} ${q.url} HTTP/1.1\r\n` + q.rawHeaders.reduce((a, h, i) => a + (i % 2 && /^origin$/i.test(q.rawHeaders[i - 1]) ? at.origin : h) + (i % 2 ? "\r\n" : ": "), "") + "\r\n"); up.write(head); up.pipe(s); s.pipe(up); }); for (const x of [up, s]) x.on("error", () => { up.destroy(); s.destroy(); }); });
  await new Promise((go) => front.listen(0, "localhost", go)); home = `http://localhost:${front.address().port}/`;
}
const line = JSON.parse(readFileSync(new URL("../../../unreal/Content/Survey/courses.json", import.meta.url))).find((c) => c.id === course), places = ["boardwalk", "street", "mixed", "uman"].indexOf(course);
const b = await pw.chromium.launch({ channel: "chrome", headless: true, args: ["--mute-audio", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"] });
const t0 = Date.now(), at = () => ((Date.now() - t0) / 1000).toFixed(0).padStart(3), all = [], bad = [];
const Keys = { gas: ["KeyW", "w", 87], left: ["KeyA", "a", 65], right: ["KeyD", "d", 68], back: ["KeyR", "r", 82], use: ["KeyE", "e", 69] }, French = { ...Keys, gas: ["KeyW", "z", 90], left: ["KeyA", "q", 81] };
async function open(name, french, where) {
  const c = await b.newContext({ viewport: { width: W, height: H } }), p = await c.newPage(), cdp = await c.newCDPSession(p), me = { name, p, keys: french ? French : Keys, held: new Set(), frames: 0, top: 0 }; all.push(me);
  if (french) await p.addInitScript(() => { const was = navigator.keyboard; Object.defineProperty(navigator, "keyboard", { value: { getLayoutMap: async () => new Map([["KeyQ", "a"], ["KeyW", "z"], ["KeyA", "q"], ["KeyZ", "w"], ["Digit1", "&"]]), lock: (k) => was?.lock?.(k), unlock: () => was?.unlock?.() } }); });
  me.key = (type, [code, key, n]) => cdp.send("Input.dispatchKeyEvent", { type, code, key, windowsVirtualKeyCode: n, nativeVirtualKeyCode: n });
  me.press = async (k) => { await me.key("rawKeyDown", k); await wait(70); await me.key("keyUp", k); };
  me.hold = async (k, on) => { if (me.held.has(k) === on) return; on ? me.held.add(k) : me.held.delete(k); await me.key(on ? "rawKeyDown" : "keyUp", me.keys[k]); };
  me.click = async (x, y) => { await p.mouse.move(x / 1.5, y / 1.5); await wait(120); await p.mouse.down(); await wait(80); await p.mouse.up(); };
  me.shot = (n) => p.screenshot({ path: `${out}/${name}-${n}.jpg`, type: "jpeg", quality: 82 }).catch(() => {});
  p.on("crash", () => { bad.push(name + " crashed"); }); p.on("pageerror", (e) => bad.push(`${name} ${e}`.slice(0, 200))); p.on("console", (m) => { if (/Fatal|abort|RuntimeError/.test(m.text())) bad.push(`${name} ${m.text()}`.slice(0, 200)); });
  p.on("websocket", (s) => {
    s.on("framereceived", ({ payload }) => { if (typeof payload !== "string") return; let m; try { m = JSON.parse(payload); } catch { return; } if (m.t === "room") me.room = m; if (m.t === "start") { me.start = m; me.kart = m.grid.findIndex((g) => g.seat === me.room.you); console.log(at(), name, "race starts, kart", me.kart); } if (m.t === "grid") { me.grid = m; console.log(at(), name, "sees somebody enter, seats", m.grid.map((g) => g.seat).join(" ")); } if (m.t === "over") { me.over = m; console.log(at(), name, "over", JSON.stringify(m.results)); } if (m.t === "error") console.log(at(), name, payload); });
    s.on("framesent", ({ payload }) => { if (typeof payload === "string" || payload[0] !== 1) return; me.frames++; for (let i = 0; i < payload[8]; i++) { const o = 12 + i * 40; if (payload[o] !== me.kart) continue; const q = [0, 1, 2, 3].map((k) => payload.readInt16LE(o + 16 + k * 2) / 32767); me.at = { t: payload.readInt32LE(4) / 1000, x: payload.readInt32LE(o + 4) / 1000, y: payload.readInt32LE(o + 8) / 1000, yaw: Math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] * q[1] + q[2] * q[2])), v: Math.hypot(payload.readInt16LE(o + 24), payload.readInt16LE(o + 26)) / 100, flags: payload[o + 1], item: payload.readInt8(o + 3), smoke: payload[o + 36], arak: payload[o + 37], ride: payload[o + 38], mercy: payload[o + 39] }; } });
  });
  await p.goto(where); await p.waitForFunction(() => document.querySelector("#cover")?.classList.contains("click"), null, { timeout: 300000 }); console.log(at(), name, "ready to click"); await p.mouse.click(1000, 160); return me;
}
const until = async (what, f, s = 90) => { for (let i = 0; i < s * 5; i++) { if (f()) return; await wait(200); } throw new Error("gave up waiting for " + what); };
async function drive(me) {
  const n = line.x.length; let flip = 0, near = -1, slow = 0, last = 0, shots = 0;
  while (!me.over) {
    await wait(45); const a = me.at; if (!a || a.t < 0) { if (a) await me.hold("gas", true); continue; }
    const far = (i) => Math.hypot(line.x[i] - a.x, line.y[i] * flip - a.y); if (!flip) flip = Math.abs(line.y[0] - a.y) < Math.abs(-line.y[0] - a.y) ? 1 : -1;
    for (let i = Math.max(0, near - 5), best = 1e9, to = near < 0 ? n : Math.min(n, near + 40); i < to; i++) if (far(i) < best) { best = far(i); near = i; }
    if (a.flags & 16 || near >= n - 2) { for (const k of ["gas", "left", "right"]) await me.hold(k, false); await wait(500); continue; }
    me.top = Math.max(me.top, a.v); me.near = near; const step = Math.hypot(line.x[1] - line.x[0], line.y[1] - line.y[0]) || 1, to = Math.min(n - 1, near + Math.round((7 + a.v * .55) / step)), turn = Math.atan2(line.y[to] * flip - a.y, line.x[to] - a.x) - a.yaw, e = Math.atan2(Math.sin(turn), Math.cos(turn));
    await me.hold("gas", Math.abs(e) < .9 || a.v < 7); await me.hold("right", e > .05); await me.hold("left", e < -.05);
    if (a.item >= 0 && Math.random() < .01) await me.press(me.keys.use);
    slow = a.t > 4 && a.v < 1.2 ? slow + 1 : 0; if (slow > 50) { slow = 0; me.stuck = (me.stuck ?? 0) + 1; await me.press(me.keys.back); }
    if (a.t - last > 25) { last = a.t; console.log(at(), me.name, `${a.t.toFixed(0)} s, ${Math.round(near / n * 100)}% of the course, ${(a.v * 3.6).toFixed(0)} km/h`); await me.shot(`race${++shots}`); }
  }
}
let code = 1;
try {
  const query = home.includes("?") ? "&" : "?", strangers = !!process.env.MATCH, host = await open("host", false, strangers ? home : home + query + "room=new"); let guest, first;
  if (strangers) {
    guest = await open("guest", true, home); await wait(5000); await host.shot("menu"); await host.click(1528, 830); await until("a public race", () => host.start); await host.shot("alone"); first = drive(host); await until("the race to be on", () => host.at?.t > 12);
    await guest.click(1528, 830); await until("a place in it", () => guest.start && host.grid, 30); if (guest.start.race !== host.start.race || guest.room.code !== host.room.code || host.grid.grid[guest.kart]?.seat !== guest.room.you) throw new Error("not in the same race");
    await until("its own kart", () => guest.at?.t > 0, 30); console.log(at(), "the guest drives kart", guest.kart, "from", guest.at.t.toFixed(1), "s"); await wait(2500); await guest.shot("entered"); await host.shot("joined");
  } else {
   await until("a room", () => host.room); const number = host.room.code; console.log(at(), "room", number);
  guest = await open("guest", true, home); await wait(5000); await guest.shot("menu"); await guest.click(1695, 916); await wait(1800); await guest.shot("friends");
  for (const d of number) { await guest.press([`Digit${d}`, "&é\"'(§è!ç"[d - 1], 0]); await wait(160); } await until("the guest", () => guest.room?.players.length === 2, 60); await wait(1500);
  if (places > 0) { await host.click(1010 + places % 5 * 178, 120 + Math.floor(places / 5) * 114); await until("the course", () => host.room.setup.course === places, 20); }
  await guest.click(346, 920); await until("ready", () => host.room.players.some((q) => q.ready), 20); await wait(1500); await host.shot("lobby"); await guest.shot("lobby");
  await host.click(346, 920); await until("the start", () => host.start && guest.start, 60);
  }
  await Promise.race([Promise.all([first ?? drive(host), drive(guest)]), wait(420000)]); await wait(5000); await host.shot("end"); await guest.shot("end");
  for (const me of all) console.log(me.name, "top speed", (me.top * 3.6).toFixed(0), "km/h, put back", me.stuck ?? 0, "times, messages a second", (me.frames / (me.at?.t || 1)).toFixed(1));
  code = all.every((m) => m.over?.results.find((r) => r.k === m.kart)?.ms > 0) && JSON.stringify(host.over.results) === JSON.stringify(guest.over.results) && !bad.length ? 0 : 1;
} catch (e) { console.log("FAILED", String(e).slice(0, 300)); for (const m of all) await m.shot("failed"); }
console.log(bad.length ? bad.slice(0, 6).join("\n") : "no errors on the pages", code ? "\nFAILED" : "\nPASSED"); await b.close(); front?.close(); front?.closeAllConnections(); process.exit(code);
