// online.mjs <build folder's address> <room server's address> <folder> <players> [course] [more switches]: hidden browser pages race each other in one room. Needs a Development build.
import { createRequire } from "node:module"; import { mkdirSync, writeFileSync } from "node:fs"; import http from "node:http"; import net from "node:net";
const pw = createRequire(process.env.PW + "/x.js")(process.env.PW), [game, rooms, out, players = 2, course = "boardwalk", more = ""] = process.argv.slice(2), secs = Number(process.env.SECS ?? 420); mkdirSync(out, { recursive: true });
// One address for both, as on the real site: the pages come from the build, /api from the room server.
const to = (path) => new URL(path.startsWith("/api/") ? rooms : game);
const front = http.createServer((q, r) => { const at = to(q.url); const up = http.request({ host: at.hostname, port: at.port, path: q.url, method: q.method, headers: { ...q.headers, ...(q.headers.origin && { origin: at.origin }) } }, (a) => { r.writeHead(a.statusCode, a.headers); a.pipe(r); }); up.on("error", () => r.destroy()); q.pipe(up); });
front.on("upgrade", (q, s, head) => { const at = to(q.url), up = net.connect(at.port, at.hostname, () => { up.write(`${q.method} ${q.url} HTTP/1.1\r\n` + q.rawHeaders.reduce((a, h, i) => a + (i % 2 && /^origin$/i.test(q.rawHeaders[i - 1]) ? at.origin : h) + (i % 2 ? "\r\n" : ": "), "") + "\r\n"); up.write(head); up.pipe(s); s.pipe(up); }); for (const x of [up, s]) x.on("error", () => { up.destroy(); s.destroy(); }); });
await new Promise((go) => front.listen(0, "localhost", go)); const home = `http://localhost:${front.address().port}/`;
const b = await pw.chromium.launch({ channel: "chrome", headless: true, args: ["--mute-audio", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"] });
const t0 = Date.now(), at = () => ((Date.now() - t0) / 1000).toFixed(0), all = []; let room;
const join = async (i) => {
  const c = await b.newContext({ viewport: { width: 960, height: 540 } }), p = await c.newPage(), me = { p, log: [], over: 0 }; all.push(me);
  p.on("console", (m) => { const t = m.text(); me.log.push(t); const r = /RACE_ROOM (\d{5})/.exec(t); if (r) room = r[1]; if (/RACE_(ONLINE|NET|RESULT)|Fatal|abort/.test(t)) console.log(at(), i, t.slice(0, 260)); if (/RACE_ONLINE/.test(t)) me.over = Date.now(); });
  p.on("crash", () => { console.log(at(), i, "PAGE CRASHED"); me.over = 1; });
  await p.goto(home + "?args=" + encodeURIComponent(`-RaceAuto=${course} -NoCount -RaceRacer=${i} -RaceRoom=${i ? room : "create"} ${i ? "" : `-RaceWait=${players}`} ${more}`));
  await p.waitForFunction(() => document.querySelector("#cover").classList.contains("click"), null, { timeout: 240000 }); await p.mouse.click(700, 200); console.log(at(), i, "clicked");
};
await join(0); while (!room && Date.now() - t0 < 300000) await new Promise((r) => setTimeout(r, 200)); console.log(at(), "room", room);
await Promise.all(Array.from({ length: players - 1 }, (_, i) => join(i + 1)));
for (let n = 0; Date.now() - t0 < secs * 1000 && all.some((x) => !x.over); n++) { await new Promise((r) => setTimeout(r, 1000)); if (n % 20 === 5) await Promise.all(all.map((x, i) => x.p.screenshot({ path: `${out}/p${i}-${at().padStart(3, "0")}.jpg`, type: "jpeg", quality: 80 }).catch(() => {}))); }
await new Promise((r) => setTimeout(r, 4000)); await Promise.all(all.map((x, i) => x.p.screenshot({ path: `${out}/p${i}-end.jpg`, type: "jpeg", quality: 80 }).catch(() => {})));
all.forEach((x, i) => writeFileSync(`${out}/log${i}.txt`, x.log.join("\n"))); await b.close(); front.close(); front.closeAllConnections(); process.exit(all.every((x) => x.over > 1) ? 0 : 1);
