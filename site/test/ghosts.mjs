// Pretend players for trying the real game against: node test/ghosts.mjs http://localhost:8799 <room number, or quick> <how many>
// They get ready, drive the course at 20 metres a second, finish, and wait for the next race. Ctrl-C sends them home.
import { readFileSync } from "node:fs";
import { Player, wait } from "./player.mjs";

const [site = "", code = "", count = ""] = process.argv.slice(2);
if (!/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(site) || !/^(quick|[1-9]\d{4})$/.test(code) || !/^[1-8]$/.test(count)) {
  console.error("node test/ghosts.mjs <http://localhost:8799> <room number, or quick> <1 to 8>"); process.exit(1);
}
const Speed = 20, Centre = 0.27; // The game sends the middle of the kart's weight, this far above the ground.
const courses = JSON.parse(readFileSync(new URL("../../unreal/Content/Survey/courses.json", import.meta.url), "utf8")).map(({ x, y, z, id }) => {
  const s = [0];
  for (let i = 1; i < x.length; ++i) s.push(s[i - 1] + Math.hypot(x[i] - x[i - 1], y[i] - y[i - 1], z[i] - z[i - 1]));
  return { x, y, z, s, id, length: s.at(-1) };
});
/** A place on the course: `along` metres from its start and `side` metres to the right of its middle. */
function at(c, along, side) {
  let a = 0, b = c.s.length - 1;
  while (b - a > 1) { const m = (a + b) >> 1; if (c.s[m] <= along) a = m; else b = m; }
  const f = Math.min(1, (along - c.s[a]) / (c.s[b] - c.s[a])), mix = (v) => v[a] + (v[b] - v[a]) * f, yaw = Math.atan2(c.y[b] - c.y[a], c.x[b] - c.x[a]);
  return { x: mix(c.x) - Math.sin(yaw) * side, y: mix(c.y) + Math.cos(yaw) * side, z: mix(c.z) + Centre, yaw };
}

const ask = (path) => fetch(`${site}/api/rooms${path}`, { method: "POST", body: '{"v":2}' }).then((r) => r.json());
async function ghost(i) {
  const room = code === "quick" ? (await ask("/quick")).code : code, name = `Ghost ${i + 1}`;
  if (!room) return console.log(`${name}: no room`);
  const p = new Player(site, room, { racer: (i + 1) % 10, name }), done = new Set();
  const karts = () => {
    const { grid, setup, at: signal, race } = p.start, c = courses[setup.course] ?? courses[0], t = Math.max(0, (Date.now() - signal) / 1000);
    return p.karts.map((k) => {
      // The game's own starting places: pairs, the first kart in front.
      const from = 8 + (grid.length - 1 - k) * 3.1, along = Math.min(from + Speed * t, c.length - 1);
      if (along >= c.length - 26 && !done.has(`${race}:${k}`)) { done.add(`${race}:${k}`); p.done(Math.round(((c.length - 26 - from) / Speed) * 1000), k); }
      return { k, ...at(c, along, k & 1 ? 1.35 : -1.35), v: t > 0 && along < c.length - 1 ? Speed : 0 };
    });
  };
  p.ontext = (m) => {
    if (m.t === "start") { console.log(`${name}: race ${m.race} on ${courses[m.setup.course]?.id ?? "a course without a line, so on boardwalk's"}, kart ${m.grid.findIndex((g) => g.seat === p.room.you)}`); p.park(); p.beat = setInterval(() => { const mine = p.room.state === "race" ? karts() : []; if (mine.length) p.tell(mine); }, 1000 / 15); }
    if (m.t === "over") { console.log(`${name}: over, ${m.results.filter((r) => r.ms).length} of ${m.results.length} finished`); p.park(); }
    if (m.t === "room" && m.state === "lobby" && !p.seat.ready) p.say({ t: "me", ready: true });
    if (m.t === "room" && m.state === "race" && p.seat.away) p.say({ t: "back" });
  };
  await p.until("arrival", () => p.room || p.closed);
  if (!p.closed) console.log(`${name}: in room ${room}, seat ${p.room.you}`);
  while (!p.closed) await wait(200);
  console.log(`${name}: sent home (${p.closed})`);
}
await Promise.all(Array.from({ length: Number(count) }, (_, i) => ghost(i)));
process.exit(0);
