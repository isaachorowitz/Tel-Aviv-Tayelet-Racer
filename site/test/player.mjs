// A pretend player: the smallest thing that speaks docs/multiplayer.md. Used by the tests and by ghosts.mjs.
import { randomBytes } from "node:crypto";
export const wait = (ms) => new Promise((r) => setTimeout(r, ms));
export const newId = () => randomBytes(16).toString("hex");

/** A state message. Each kart: { k, x, y, z, yaw, v } in metres, radians and metres a second. */
export function state(race, ms, karts) {
  const b = Buffer.alloc(12 + 40 * karts.length);
  b[0] = 1; b[1] = race & 255; b.writeInt32LE(Math.round(ms), 4); b[8] = karts.length;
  karts.forEach((c, i) => {
    const o = 12 + 40 * i, yaw = c.yaw ?? 0, v = c.v ?? 0;
    b[o] = c.k; b[o + 1] = v > 0 ? 1 : 0; b.writeInt8(c.item ?? -1, o + 3);
    b.set([c.smoke ?? 0, c.arak ?? 0, c.ride ?? 0, c.mercy ?? 0], o + 36);
    [c.x ?? 0, c.y ?? 0, c.z ?? 0].forEach((m, j) => b.writeInt32LE(Math.round(m * 1000), o + 4 + 4 * j));
    [0, 0, Math.sin(yaw / 2), Math.cos(yaw / 2)].forEach((q, j) => b.writeInt16LE(Math.round(q * 32767), o + 16 + 2 * j));
    [v * Math.cos(yaw), v * Math.sin(yaw), 0].forEach((m, j) => b.writeInt16LE(Math.round(m * 100), o + 24 + 2 * j));
  });
  return b;
}
export function item(race, kart, index = 0) {
  const b = Buffer.alloc(32); b[0] = 2; b[1] = race & 255; b[5] = kart; b[6] = 255; b[7] = index; b[10] = 255; return b;
}

export class Player {
  log = []; bin = []; closed = 0; room = null; start = null; over = null;
  constructor(site, code, { id = newId(), racer = 0, name = "", v = 2, enter = false, headers = {} } = {}) {
    this.id = id;
    this.ws = new WebSocket(`${site.replace(/^http/, "ws")}/api/rooms/${code}/ws?v=${v}&id=${id}&racer=${racer}&name=${encodeURIComponent(name)}${enter ? "&enter=1" : ""}`, { headers });
    this.ws.binaryType = "arraybuffer";
    this.ws.addEventListener("message", (e) => {
      if (typeof e.data !== "string") { const b = Buffer.from(e.data); this.log.push(b); this.bin.push(b); this.onbin?.(b); return; }
      const m = JSON.parse(e.data); this.log.push(m);
      if (m.t === "room") this.room = m; else if (m.t === "start") { this.start = m; this.over = null; } else if (m.t === "grid" && this.start?.race === m.race) this.start = { ...this.start, grid: m.grid }; else if (m.t === "over") this.over = m;
      this.ontext?.(m);
    });
    this.ws.addEventListener("close", (e) => { this.closed = e.code; clearInterval(this.beat); });
    this.ws.addEventListener("error", () => {});
  }
  say(m) { this.ws.send(JSON.stringify(m)); }
  send(b) { if (this.ws.readyState === 1) this.ws.send(b); }
  /** Waits until something is true, and fails with its name when it never is. */
  async until(what, is, ms = 5000) {
    const end = Date.now() + ms;
    while (!is(this)) { if (Date.now() > end) throw new Error(`Never happened: ${what}. Room: ${JSON.stringify(this.room)} closed ${this.closed}`); await wait(10); }
    return this;
  }
  get seat() { return this.room.players.find((p) => p.seat === this.room.you); }
  /** The karts this player speaks for, worked out the way the game does. */
  get karts() {
    const { you, host, players } = this.room, there = new Set(players.filter((p) => !p.away).map((p) => p.seat));
    return this.start.grid.flatMap((g, k) => ((there.has(g.seat) ? g.seat : host) === you ? [k] : []));
  }
  get kart() { return this.start.grid.findIndex((g) => g.seat === this.room.you); }
  /** Keeps telling where its karts are, as a running game does. */
  drive(perSecond = 15, at = (k) => ({ k })) {
    clearInterval(this.beat);
    this.beat = setInterval(() => { const mine = this.karts; if (mine.length && this.room.state === "race") this.tell(mine.map(at)); }, 1000 / perSecond);
    return this;
  }
  tell(karts) { this.send(state(this.start.race, Date.now() - this.start.at, karts)); }
  park() { clearInterval(this.beat); return this; }
  done(ms = 1000, k = this.kart) { this.say({ t: "done", race: this.start.race, k, ms, hits: 2 }); }
  leave() { this.ws.close(1000); }
}
