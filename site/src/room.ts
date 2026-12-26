import { DurableObject } from "cloudflare:workers";
import { clubIdentity, rankRace } from "./club";
import type { News } from "./lobby";
import { Racers } from "./roster";

export const Version = 2;
/** How many the game has. A quick race uses only the first courses, which come with the game: nobody should wait there for another download. */
const Courses = 10;
const bundledCourse = (like?: number) => {
  if (like !== undefined && Number.isInteger(like) && like >= 0 && like < Courses && like !== 3) return like;
  const index = dice(Courses - 1);
  return index < 3 ? index : index + 1; // Uman has a separate download.
};
/** The refusals, as WebSocket close codes. docs/multiplayer.md lists them for the game. */
export const Refused = { old: 4001, full: 4002, none: 4003, off: 4004, limit: 4005, elsewhere: 4006 } as const;
/**
 * Everyone's way to everyone else goes through the room, so it sits near most players. Of the places Cloudflare can put it,
 * Western Europe is the closest to Tel Aviv as well as to Europe: Israel's cables land in Marseille and Milan. "me" exists as a name only.
 */
export const Near = { locationHint: "weur" } as const;

const StateBytes = 40, Items = 22;
const Second = 1_000, Minute = 60 * Second;
export const Limits = {
  seats: 8, bytes: 2_048, guest: { messages: 60, bytes: 24_000 }, host: { messages: 90, bytes: 40_000 },
  race: 10 * Minute, life: 120 * Minute, idle: 10 * Minute, empty: 30 * Second,
  /** A lost connection keeps its seat this long. */ keep: 20 * Second,
  /** From the start message to the start signal, and how long before the signal karts are first passed on. */ lead: 7_200, early: 5 * Second,
  /** Silence in a race after which the host drives for somebody. */ quiet: 2_500, /** The same when nobody at all is heard. */ silent: 10 * Second,
  /** After the first person finishes. */ rest: Minute, gather: 10 * Second,
  /** How long after the start signal of a public race a newcomer may still take over a computer rival. */ enter: 75 * Second,
};
/** Shorter waits, for the tests on this machine. */
export type Quicker = Partial<Record<"race" | "life" | "idle" | "empty" | "keep" | "lead" | "rest" | "enter", number>>;

export type Setup = { course: number; balagan: boolean; sunset: boolean; level: number; field: number };
/** `since` is the order of arrival. `gone` is when the connection was lost, 0 while it is there. `enters` is a game that can go into a race that is on, and understands when others do. */
type Seat = { player?: string; style?: number; id: string; seat: number; racer: number; name: string; ready: boolean; since: number; gone: number; away: boolean; enters?: boolean };
type Slot = { style?: number; seat: number; racer: number; name: string };
type Result = { k: number; ms: number; hits: number };
/** All that a room has to remember. It is saved whenever it changes, so a room put to sleep or moved to another machine goes on where it was. */
type State = {
  version: number; code: string; quick: boolean; quicker?: Quicker; opened: number; touched: number; empty: number; arrivals: number; news: number;
  state: "lobby" | "race" | "over"; setup: Setup; startsAt: number; host: number; seats: Seat[];
  race: number; at: number; seed: number; grid: Slot[]; done: Result[]; first: number; alone: number;
  botDeadline?: number;
  entrants?: Record<number, string>; // Public account ids only, never sent with a room snapshot.
  ranked?: { id: string; ms: number; late: boolean }[];
};
/** One connection. `karts` has a bit for each kart this player may speak for. `messages` and `bytes` are what is left of the allowance. */
type Link = { checked?: boolean; ws: WebSocket; id: string; seat: number; karts: number; hears: boolean; heard: number; at: number; messages: number; bytes: number };

const whole = (v: unknown, from: number, to: number, or: number) => (typeof v === "number" && Number.isInteger(v) && v >= from && v <= to ? v : or);
const clean = (v: unknown) => (typeof v === "string" ? [...v.replace(/\p{C}/gu, "").trim()].slice(0, 12).join("") : "");
const here = (p: Seat) => !p.gone && !p.away;
function disconnected(p: Seat) { p.gone = Date.now(); p.away = false; p.ready = false; }
const dice = (n: number) => Math.floor(Math.random() * n);
/** A public race: a surprise, except for what the player who opened the room had chosen. A course that not every game has yet is not taken from them. */
const surprise = (like: Partial<Setup> = {}): Setup => ({ course: bundledCourse(like.course), balagan: like.balagan ?? true, sunset: like.sunset ?? false, level: whole(like.level, 0, 2, 1), field: 8 });

/** One object for each room. It passes messages on, keeps the clock and the seats, and knows nothing about karts beyond whose they are. */
export class Room extends DurableObject<Env> {
  private s?: State;
  private links = new Map<WebSocket, Link>();
  private alarmAt = 0;
  /** When the watch over quiet people last looked, and when the room last came back from standing still itself. */
  private looked = 0; private woke = 0;
  private told = "";
  /** The newest state from each seat, oldest first, for a game that was asleep. Only while a race is on. */
  private last = new Map<number, ArrayBuffer>();
  private saving?: ReturnType<typeof setTimeout>;
  private watching?: ReturnType<typeof setInterval>;

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    this.ctx.blockConcurrencyWhile(async () => {
      const s = (this.s = this.ctx.storage.kv.get<State>("room"));
      if (!s) return;
      if (s.version !== Version) return this.shut(Refused.old, "Update the game");
      if (this.env.ROOMS !== "on") return this.shut(Refused.off, "Rooms are off");
      this.alarmAt = (await this.ctx.storage.getAlarm()) ?? 0;
      for (const ws of this.ctx.getWebSockets()) {
        const id = ws.deserializeAttachment() as string | null, p = s.seats.find((x) => x.id === id);
        if (p && ws.readyState === WebSocket.OPEN) this.link(ws, p);
      }
      // After a move to another machine nobody is connected any more: their seats wait for them like any lost connection.
      const lost = s.seats.filter((p) => !p.gone && !this.linkOf(p.seat));
      for (const p of lost) disconnected(p);
      if (lost.length) this.turn();
      else { this.own(); this.watch(); }
    });
  }

  /** Called by the lobby, once, before anyone hears the number. */
  open(code: string, quick: boolean, quicker?: Quicker, like?: Partial<Setup>) {
    const t = Date.now();
    this.s = {
      version: Version, code, quick, quicker, opened: t, touched: t, empty: t, arrivals: 0, news: 0, state: "lobby", setup: quick ? surprise(like) : { course: 0, balagan: true, sunset: false, level: 1, field: 8 },
      startsAt: 0, host: -1, seats: [], race: 0, at: 0, seed: 0, grid: [], done: [], first: 0, alone: 0,
    };
    this.told = "";
    this.save();
    this.plan();
  }

  /** A player arrives. The answer is the connection, or the number of a refusal for the Worker to pass on. */
  override async fetch(request: Request) {
    const s = this.s, q = new URL(request.url).searchParams, id = q.get("id") ?? "", t = Date.now();
    const no = (why: number) => new Response(null, { status: 409, headers: { "X-Refused": String(why) } });
    if (q.get("v") !== String(Version)) return no(Refused.old);
    if (!s) return no(Refused.none);
    if (this.expired(t)) { await this.shut(Refused.none, "This room has closed"); return no(Refused.none); }
    // An alarm can be late. Never let a join reclaim an expired reservation.
    if (this.release(t)) this.turn();
    let p = s.seats.find((x) => x.id === id);
    const back = p;
    if (!p) {
      const seat = this.free();
      if (seat < 0) return no(Refused.full);
      // A reused number must not make a spectator eligible for the previous driver's results.
      if (s.state !== "race") for (const g of s.grid) if (g.seat === seat) g.seat = -1;
      p = { id, seat, racer: 0, name: "", ready: false, since: ++s.arrivals, gone: 0, away: false, enters: q.get("enter") === "1" };
      s.seats.push(p);
    }
    if (!back || s.state === "lobby") { p.racer = whole(Number(q.get("racer") ?? 0), 0, Racers - 1, p.racer); if (!s.quick) p.name = clean(q.get("name")); }
    if (!back || s.state === "lobby") p.style = whole(Number(q.get("style")), 0, 63, 0);
    const old = this.linkOf(p.seat);
    if (old) this.cut(old, Refused.elsewhere, "Joined somewhere else");
    const { 0: theirs, 1: ours } = new WebSocketPair();
    this.ctx.acceptWebSocket(ours);
    ours.serializeAttachment(id);
    this.link(ours, p);
    // Their game may have to load the race again, so the host keeps driving until it says "back".
    const racing = s.state === "race" && s.grid.some((g) => g.seat === p.seat);
    p.gone = 0; p.away = racing;
    if (racing) this.say(ours, this.startMessage());
    if (back && s.state !== "race" && s.grid.some((g) => g.seat === p.seat)) this.say(ours, this.results());
    const entered = !back && p.enters && this.enter(p, ours);
    s.touched = t;
    this.turn();
    // A newcomer has to know its own seat, from the room message, before it can find itself on the grid.
    if (entered) this.say(ours, this.startMessage());
    if (racing && s.state === "race") {
      // A running game ignores a repeated start for the same race. Catch it up before "back".
      if (s.quick && p.enters) this.say(ours, JSON.stringify({ t: "grid", race: s.race, grid: s.grid }));
      for (const d of s.done) this.say(ours, JSON.stringify({ t: "done", race: s.race, ...d }));
    }
    return new Response(null, { status: 101, webSocket: theirs });
  }

  override webSocketMessage(ws: WebSocket, m: string | ArrayBuffer) {
    const l = this.links.get(ws), s = this.s;
    if (!l || !s) return;
    const t = Date.now(), size = typeof m === "string" ? (m.length > Limits.bytes ? m.length : new TextEncoder().encode(m).length) : m.byteLength;
    if (size > Limits.bytes || !this.allowed(l, l.seat === s.host ? Limits.host : Limits.guest, t, size)) { this.lose(l, Refused.limit, "Too much"); return; }
    if (typeof m === "string") this.hear(l, m, t);
    else this.pass(s, l, m, t);
  }
  override webSocketClose(ws: WebSocket) { const l = this.links.get(ws); if (l) this.lose(l); }
  override webSocketError(ws: WebSocket) { const l = this.links.get(ws); if (l) this.lose(l); }

  /** The hot path: 120 of these a second in a full race. No JSON, nothing saved, nothing copied. */
  private pass(s: State, l: Link, m: ArrayBuffer, t: number) {
    if (s.state !== "race" || t < s.at - Limits.early) return;
    const b = new Uint8Array(m), n = b.length;
    if (n < 12 || b[1] !== (s.race & 255) || b[2] || b[3]) return;
    const data = new DataView(m);
    if (b[0] === 1) {
      if (!b[8] || b[8] > Limits.seats || n !== 12 + StateBytes * b[8] || b[9] || b[10] || b[11]) return;
      const ms = data.getInt32(4, true), previous = this.last.get(l.seat);
      if (ms < -Limits.early || ms > t - s.at + Limits.early || (previous && ms < new DataView(previous).getInt32(4, true))) return;
      let seen = 0;
      for (let i = 12; i < n; i += StateBytes) {
        const k = b[i]!, item = data.getInt8(i + 3);
        if (k >= s.grid.length || !(l.karts & (1 << k)) || (seen & (1 << k)) || item < -1 || item >= Items) return;
        seen |= 1 << k;
      }
      // Invalid traffic must never keep a silent host in charge.
      l.heard = t;
      this.last.delete(l.seat); this.last.set(l.seat, m);
    } else {
      if (b[0] !== 2 || n !== 32 || b[4]! > 5 || b[5]! >= s.grid.length || !(l.karts & (1 << b[5]!)) || b[7]! >= Items) return;
      if ((b[6] !== 255 && b[6]! >= s.grid.length) || (b[10] !== 255 && b[10]! >= s.grid.length)) return;
      // The five floats include world coordinates and values converted to integers by the game.
      for (let i = 12; i < n; i += 4) if (!(Math.abs(data.getFloat32(i, true)) <= 16_777_216)) return;
      if (b[4] === 1) {
        // Boosts, shields and self-applied effects never emit Hit. Contact sends seconds, direction and outcome.
        const seconds = data.getFloat32(12, true), direction = data.getFloat32(16, true), outcome = data.getFloat32(20, true);
        if ([3, 4, 10, 12, 13, 15].includes(b[7]!) || seconds <= 0 || seconds > 10 || Math.abs(direction) !== 1 || ![0, 1, 2].includes(outcome)) return;
      }
      if (b[4] === 5 && (b[11]! > 2 || (b[11] === 1 && b[10] === 255))) return;
    }
    for (const o of this.links.values()) if (o !== l && o.hears) try { o.ws.send(m); } catch { /* It is closing, and its close event does the rest. */ }
  }

  /** What is left of a player's allowance fills up all the time, to three seconds' worth, because a hiccup on the way delivers many messages at once. */
  private allowed(l: Link, rate: { messages: number; bytes: number }, t: number, size: number) {
    const dt = Math.max(0, t - l.at) / 1000;
    l.at = t;
    l.messages = Math.min(3 * rate.messages, l.messages + dt * rate.messages) - 1;
    l.bytes = Math.min(3 * rate.bytes, l.bytes + dt * rate.bytes) - size;
    return l.messages >= 0 && l.bytes >= 0;
  }

  private hear(l: Link, text: string, t: number) {
    let m: Record<string, unknown>;
    try { m = JSON.parse(text); } catch { return; }
    const s = this.s!, p = s.seats.find((x) => x.seat === l.seat);
    if (!m || typeof m !== "object" || !p) return;
    if (m.t === "club") {
      // One check per socket. A delayed response cannot enroll a spectator or a late replacement.
      if (!s.quick || s.state !== "lobby" || l.checked || typeof m.token !== "string" || !/^[a-f0-9]{64}$/.test(m.token)) return;
      l.checked = true;
      this.ctx.waitUntil(clubIdentity(this.env, m.token).then(id => {
        if (id && this.s === s && this.links.get(l.ws) === l && s.state === "lobby" && s.seats.includes(p)) {
          p.player = id;
          this.save();
        }
      }).catch(() => {}));
      return;
    }
    if (m.t === "ping") { if (Number.isFinite(m.c)) this.say(l.ws, JSON.stringify({ t: "pong", c: m.c, s: t })); return; }
    const lobby = s.state === "lobby", rules = lobby && !s.quick && s.host === l.seat;
    if (m.t === "me" && lobby) {
      const { racer, name, ready } = p;
      p.racer = whole(m.racer, 0, Racers - 1, p.racer);
      if (typeof m.name === "string" && !s.quick) p.name = clean(m.name);
      if (typeof m.ready === "boolean") p.ready = m.ready;
      if (racer === p.racer && name === p.name && ready === p.ready) return;
    } else if (m.t === "set" && rules && m.setup && typeof m.setup === "object") {
      const to = m.setup as Record<string, unknown>, was = s.setup, yes = (v: unknown, or: boolean) => (typeof v === "boolean" ? v : or);
      s.setup = { course: whole(to.course, 0, Courses - 1, was.course), balagan: yes(to.balagan, was.balagan), sunset: yes(to.sunset, was.sunset), level: whole(to.level, 0, 2, was.level), field: whole(to.field, 1, 8, was.field) };
      if (was.course === s.setup.course && was.balagan === s.setup.balagan && was.sunset === s.setup.sunset && was.level === s.setup.level && was.field === s.setup.field) return;
    } else if (m.t === "go" && rules) {
      this.start(t);
    } else if (m.t === "done" && s.state === "race" && m.race === s.race && t >= s.at) {
      const k = whole(m.k, 0, Limits.seats - 1, -1), ms = whole(m.ms, 1, 3_600_000, 0);
      if (k < 0 || !ms || !((l.karts >> k) & 1) || s.done.some((d) => d.k === k)) return;
      const d = { k, ms, hits: whole(m.hits, 0, 9_999, 0) };
      s.done.push(d);
      const id = s.entrants?.[l.seat];
      if (id && p.player === id && !p.away && s.grid[k]?.seat === l.seat && ms >= 15000 && Math.abs(ms - (t - s.at)) <= 3500)
        s.ranked?.push({ id, ms, late: false });
      // Only a person who crossed the line starts the last minute, not a kart the host drove for them.
      if (s.grid[k]!.seat === l.seat) s.first ||= t;
      this.tell(JSON.stringify({ t: "done", race: s.race, ...d }), l);
    } else if (m.t === "back" && p.away) {
      // First where everyone is. The host's message also says where this player's own kart was driven to.
      for (const [seat, was] of this.last) if (seat !== l.seat) try { l.ws.send(was); } catch { /* It is closing. */ }
      this.last.delete(l.seat);
      p.away = false; l.heard = t;
    } else if (m.t === "again" && s.state === "over") {
      // Keep the final grid and times until start() replaces them. A reconnecting game
      // needs the shared results before the lobby message takes it out of racing.
      s.state = "lobby"; s.startsAt = 0;
      if (s.quick) s.setup = surprise();
      for (const x of s.seats) { x.ready = false; x.away = false; }
    } else return;
    s.touched = t;
    // Holding an arrow key down in the lobby sends many of these, so they are saved together a second later.
    this.turn(lobby && s.state === "lobby");
  }

  /** The lowest free seat, or -1. A kart belongs to its seat until the race is over, so a newcomer never gets one with a kart. */
  private free() {
    const s = this.s!;
    for (let i = 0; i < Limits.seats; ++i) if (!s.seats.some((p) => p.seat === i) && !(s.state === "race" && s.grid.some((g) => g.seat === i))) return i;
    return -1;
  }

  /** The karts of a public race that a newcomer may take over: rivals, and those whose driver has left for good. None once somebody is home, or while a game is there that would not understand it. */
  private spare() {
    const s = this.s!;
    if (!s.quick || s.state !== "race" || s.first || Date.now() >= s.at + this.wait("enter") || !s.seats.every((p) => p.enters)) return [];
    return s.grid.flatMap((g, k) => (s.seats.some((p) => p.seat === g.seat) || s.done.some((d) => d.k === k) ? [] : [k]));
  }
  /** Puts a newcomer into the race that is on. The host goes on driving the kart until their game says "back", exactly as for somebody who lost the connection. */
  private enter(p: Seat, but: WebSocket) {
    const s = this.s!, open = this.spare();
    if (!open.length) return false;
    // Best is the rival with the face they picked: then nobody sees a driver change. A kart in the middle of the grid gives them somebody to pass and somebody to hold off.
    const middle = (k: number) => Math.abs(k - s.grid.length / 2), k = open.find((x) => s.grid[x]!.racer === p.racer) ?? open.sort((a, b) => middle(a) - middle(b))[0]!;
    s.grid[k] = { seat: p.seat, racer: p.racer, name: p.name, style: p.style };
    p.away = true;
    this.tell(JSON.stringify({ t: "grid", race: s.race, grid: s.grid }), this.links.get(but));
    return true;
  }

  private start(t: number) {
    const s = this.s!, racers = new Set(s.seats.map((p) => p.racer)), people: Slot[] = s.seats.map(({ seat, racer, name, style }) => ({ seat, racer, name, ...(style ? { style } : {}) }));
    const others = Array.from({ length: Racers }, (_, r) => r).filter((r) => !racers.has(r)), mix = <T>(a: T[]) => { for (let i = a.length - 1; i > 0; --i) { const j = dice(i + 1); [a[i], a[j]] = [a[j]!, a[i]!]; } return a; };
    mix(others);
    const rivals = others.slice(0, Math.max(0, s.setup.field - people.length)).map((racer) => ({ seat: -1, racer, name: "" }));
    s.state = "race"; s.race += 1; s.at = t + this.wait("lead"); s.seed = 1 + dice(2 ** 31 - 2); s.startsAt = 0;
    s.entrants = {}; s.ranked = [];
    if (s.quick) for (const p of s.seats) if (p.player) s.entrants[p.seat] = p.player;
    s.grid = mix([...people, ...rivals]); s.done = []; s.first = s.alone = 0; delete s.botDeadline;
    this.last.clear();
    this.tell(this.startMessage());
    this.ctx.waitUntil(this.lobby().race("online").catch(() => {}));
  }
  private startMessage() {
    const { race, at, seed, setup, grid } = this.s!;
    return JSON.stringify({ t: "start", race, at, seed, setup, grid });
  }

  private results() {
    const s = this.s!, results: Result[] = [...s.done].sort((a, b) => a.ms - b.ms);
    s.grid.forEach((_, k) => { if (!s.done.some((d) => d.k === k)) results.push({ k, ms: 0, hits: 0 }); });
    return JSON.stringify({ t: "over", race: s.race, results });
  }

  private finish(t: number) {
    const s = this.s!;
    this.tell(this.results());
    s.state = "over"; s.touched = t;
    const results = s.ranked;
    delete s.ranked; delete s.entrants;
    if (s.quick && results && results.length >= 2 && new Set(results.map(p => p.id)).size === results.length)
      this.ctx.waitUntil(rankRace(this.env, [s.code, s.opened, s.race].join("_"), s.at, results, s.setup.course).catch(() => {}));
    this.last.clear();
    if (s.first) this.ctx.waitUntil(this.lobby().race("onlineDone").catch(() => {}));
  }

  /** Who is in this race and still there. */
  private racing() {
    const s = this.s!;
    return s.seats.filter((p) => here(p) && s.grid.some((g) => g.seat === p.seat));
  }

  /** After anything has changed: who is host, whether something starts or ends, whose kart is whose. Then everyone is told and it is saved. */
  private turn(soft = false) {
    const s = this.s!, t = Date.now(), present = s.seats.filter(here).sort((a, b) => a.since - b.since);
    s.empty = this.links.size ? 0 : s.empty || t;
    if (s.state === "lobby" && s.quick) {
      s.startsAt = present.length ? s.startsAt || t + Limits.gather : 0;
      if (present.length && present.every((p) => p.ready)) this.start(t);
    }
    if (s.state === "race") {
      const there = this.racing(), over = (p: Seat) => s.done.some((d) => s.grid[d.k]!.seat === p.seat);
      s.alone = there.length ? 0 : s.alone || t;
      const held = s.seats.some((p) => s.grid.some((g) => g.seat === p.seat));
      // With nobody there and nobody home yet, everyone may be back in a second: a hidden tab, or a room that moved.
      if (there.length && there.every(over)) {
        // Give moving computer racers a short chance to report their actual finish.
        // Without this every viewer extrapolates from a different network sample.
        const frame = this.last.get(s.host);
        let running = false;
        if (frame) {
          const bytes = new Uint8Array(frame);
          for (let i = 12; i < bytes.length; i += StateBytes) {
            const k = bytes[i]!;
            const speed = Math.hypot(new DataView(frame).getInt16(i + 24, true), new DataView(frame).getInt16(i + 26, true));
            if (speed >= 100 && s.grid[k]?.seat === -1 && !s.done.some(d => d.k === k)) running = true;
          }
        }
        if (running) s.botDeadline ||= t + 10 * Second;
        // A room restart clears the last packets, but not the recorded deadline.
        const pending = s.grid.some((g,k) => g.seat === -1 && !s.done.some(d => d.k === k));
        if (!pending || !s.botDeadline || t >= s.botDeadline) this.finish(t);
      } else if (!there.length) {
        if (s.botDeadline ? t >= s.botDeadline : s.first || !held || t >= s.alone + this.wait("keep")) this.finish(t);
      } else {
        // An unfinished driver returned. A stale deadline would re-arm the alarm
        // every 50 ms until that driver finished or the race timed out.
        delete s.botDeadline;
      }
    }
    // The host's game drives the computer rivals, so in a race it has to be someone who is in it.
    const able = s.state === "race" ? this.racing().sort((a, b) => a.since - b.since) : present, host = s.seats.find((p) => p.seat === s.host);
    if (!able.some((p) => p.seat === s.host)) s.host = able[0]?.seat ?? host?.seat ?? s.seats[0]?.seat ?? -1;
    this.own();
    const players = s.seats.map((p) => ({ seat: p.seat, racer: p.racer, name: p.name, ready: p.ready, away: !here(p) }));
    for (const l of this.links.values()) this.say(l.ws, JSON.stringify({ t: "room", code: s.code, public: s.quick, you: l.seat, host: s.host, state: s.state, setup: s.setup, startsAt: s.startsAt, players }));
    this.report();
    // The last ready message can start a public race during this turn.
    if (soft && s.state === "lobby") this.saving ??= setTimeout(() => this.save(), Second);
    else this.save();
    this.plan();
    this.watch();
  }

  /** A kart belongs to its seat, or to the host when it is a computer rival or nobody is there to drive it. */
  private own() {
    const s = this.s!;
    for (const l of this.links.values()) { l.karts = 0; l.hears = !s.seats.find((p) => p.seat === l.seat)?.away; }
    if (s.state !== "race") return;
    const there = this.racing();
    s.grid.forEach((g, k) => { const l = this.linkOf(there.some((p) => p.seat === g.seat) ? g.seat : there.some((p) => p.seat === s.host) ? s.host : -1); if (l) l.karts |= 1 << k; });
  }

  /** Looks for people who went quiet, only while a race is on and somebody is in it. */
  private watch() {
    const on = this.s?.state === "race" && this.racing().length > 0;
    if (!on) { clearInterval(this.watching ?? null); this.watching = undefined; }
    else if (this.watching === undefined) this.looked = this.woke = Date.now(), this.watching = setInterval(() => {
      const s = this.s, t = Date.now();
      if (!s || s.state !== "race") return this.watch();
      // This look came late, so it was the room that stood still. What people sent meanwhile is still waiting to be read: nobody was quiet.
      if (t - this.looked > Second) this.woke = t;
      this.looked = t;
      const people = this.racing().map((p) => ({ p, silent: t - Math.max(this.linkOf(p.seat)?.heard ?? 0, s.at, this.woke) }));
      let quiet = people.filter((x) => x.silent > Limits.quiet).map((x) => x.p);
      // Everybody at the same moment is a line that stands still, not people who left. Calling them all away would only take each kart from the one person driving it.
      if (quiet.length > 1 && quiet.length === people.length && people.some((x) => x.silent < Limits.silent)) quiet = [];
      for (const p of quiet) p.away = true;
      if (quiet.length) this.turn();
    }, 250);
  }

  /** The one alarm is set for the next thing that can happen by itself. Every one of them ends in a change that takes it off this list, and the room's own end is always on it. */
  private plan() {
    const s = this.s!, next = [s.opened + this.wait("life")];
    if (s.state === "race" && s.botDeadline) next.push(s.botDeadline);
    if (s.empty) next.push(s.empty + this.wait("empty"));
    for (const p of s.seats) if (p.gone) next.push(p.gone + this.wait("keep"));
    if (s.state === "race") { next.push(s.at + this.wait("race")); if (s.first) next.push(s.first + this.wait("rest")); if (s.alone) next.push(s.alone + this.wait("keep")); }
    else { next.push(s.touched + this.wait("idle")); if (s.startsAt) next.push(s.startsAt); }
    const at = Math.max(Math.min(...next), Date.now() + 50);
    // An alarm that is too early costs one look. Moving it at every touch would cost a write each time.
    if (this.alarmAt && this.alarmAt <= at) return;
    this.alarmAt = at;
    this.ctx.storage.setAlarm(at);
  }

  private expired(t: number) {
    const s = this.s!;
    return t >= s.opened + this.wait("life") || (s.empty && t >= s.empty + this.wait("empty")) || (s.state !== "race" && t >= s.touched + this.wait("idle"));
  }

  private release(t: number) {
    const s = this.s!, stay = s.seats.filter((p) => !p.gone || t < p.gone + this.wait("keep"));
    if (stay.length === s.seats.length) return false;
    for (const p of s.seats) if (!stay.includes(p)) this.last.delete(p.seat);
    s.seats = stay;
    // Return expired public seats to the bot pool, even when all eight started as people.
    // Announce the vacancy first so a reused seat number still changes the driver's identity.
    if (s.quick && s.state === "race" && stay.every((p) => p.enters)) {
      let changed = false;
      for (const g of s.grid) if (g.seat >= 0 && !stay.some((p) => p.seat === g.seat)) { g.seat = -1; changed = true; }
      if (changed) this.tell(JSON.stringify({ t: "grid", race: s.race, grid: s.grid }));
    }
    return true;
  }

  override async alarm() {
    this.alarmAt = 0;
    const s = this.s, t = Date.now();
    if (!s) return;
    if (this.env.ROOMS !== "on") return this.shut(Refused.off, "Rooms are off");
    if (this.expired(t)) return this.shut(Refused.none, "This room has closed");
    const left = this.release(t);
    if (s.state === "race" && (t >= s.at + this.wait("race") || (s.first && t >= s.first + this.wait("rest")))) { this.finish(t); this.turn(); }
    else if (s.state === "race" && s.botDeadline && t >= s.botDeadline) this.turn();
    else if (s.startsAt && t >= s.startsAt) { this.start(t); this.turn(); }
    else if (left || (s.alone && s.state === "race" && t >= s.alone + this.wait("keep"))) this.turn();
    else this.plan();
  }

  /** The end of the room: everyone is let go and nothing of it is kept. */
  private async shut(code: number, why: string) {
    const s = this.s!;
    this.s = undefined;
    clearTimeout(this.saving ?? null); this.saving = undefined;
    this.watch();
    this.links.clear();
    for (const ws of this.ctx.getWebSockets()) try { ws.close(code, why); } catch { /* Already closed. */ }
    await this.ctx.storage.deleteAlarm();
    await this.ctx.storage.deleteAll();
    // If this is lost the lobby forgets the room by itself a minute after its longest life.
    await this.lobby().closed(s.code).catch(() => {});
  }

  /** Tells the lobby, only when something it needs has changed. */
  private report() {
    const s = this.s!, spare = this.racing().length ? this.spare().length : 0;
    // A public room is open while it gathers and, for games that can, early in a race.
    const k: Omit<News, "n"> = { players: spare ? Limits.seats - spare : s.seats.length, free: this.free() >= 0, quick: !s.quick ? 0 : s.state === "lobby" ? 1 : spare ? 2 : 0, starts: spare ? s.at + this.wait("enter") : s.startsAt }, words = JSON.stringify(k);
    if (words === this.told) return;
    this.told = words;
    this.ctx.waitUntil(this.lobby().news(s.code, { ...k, n: ++s.news }).catch(() => {}));
  }

  private save() {
    clearTimeout(this.saving ?? null); this.saving = undefined;
    if (this.s) this.ctx.storage.kv.put("room", this.s);
  }

  private link(ws: WebSocket, p: Seat) {
    const t = Date.now();
    this.links.set(ws, { ws, id: p.id, seat: p.seat, karts: 0, hears: false, heard: t, at: t, messages: 3 * Limits.guest.messages, bytes: 3 * Limits.guest.bytes });
  }
  private linkOf(seat: number) {
    for (const l of this.links.values()) if (l.seat === seat) return l;
  }
  private cut(l: Link, code?: number, why?: string) {
    this.links.delete(l.ws);
    try { l.ws.close(code, why); } catch { /* Already closed. */ }
  }
  /** The connection is over. The seat waits. */
  private lose(l: Link, code?: number, why?: string) {
    this.cut(l, code, why);
    const p = this.s?.seats.find((x) => x.seat === l.seat);
    if (!p) return;
    disconnected(p);
    this.turn();
  }

  private say(ws: WebSocket, text: string) { try { ws.send(text); } catch { /* It is closing. */ } }
  private tell(text: string, but?: Link) { for (const l of this.links.values()) if (l !== but) this.say(l.ws, text); }
  private lobby() { return this.env.LOBBY.getByName("all", Near); }
  private wait(what: keyof Quicker & keyof typeof Limits) { return this.s?.quicker?.[what] ?? Limits[what]; }
}
