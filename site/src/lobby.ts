import { DurableObject } from "cloudflare:workers";
import { Limits, Near, Refused, type Quicker, type Setup } from "./room";
import { Tlv } from "./counter";

/** No more rooms than this at once, everywhere, and from one address. */
const MaxRooms = 500, MaxFromOne = 40;
/** A seat handed out is kept this long for the player to arrive in it, and a room about to start is not offered. */
const Hold = 8_000, TooLate = 3_000;
/**
 * What a room says about itself: seats taken, a seat free, whether it is open to anyone (1 waiting for people, 2 racing with rivals to take over),
 * and when it starts by itself, or for a race until when it can be entered.
 */
export type News = { n: number; players: number; free: boolean; quick: 0 | 1 | 2; starts: number };
type Row = { code: number; n: number; players: number; free: number; quick: number; starts: number };

/** One object knows which rooms are open. It hands out their numbers, fills the public ones, and counts the races. No race passes through it. */
export class Lobby extends DurableObject<Env> {
  private sql = this.ctx.storage.sql;
  private held = new Map<number, number[]>();
  private opening = new Map<number, Promise<unknown>>();

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS rooms(code INTEGER PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0, players INTEGER NOT NULL DEFAULT 0, free INTEGER NOT NULL DEFAULT 1,
        quick INTEGER NOT NULL, starts INTEGER NOT NULL DEFAULT 0, until INTEGER NOT NULL, whose TEXT NOT NULL) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS days(day TEXT PRIMARY KEY, online INTEGER NOT NULL DEFAULT 0, onlineDone INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;`);
  }

  /** Rooms take themselves off the list. One that died without a word goes when its longest life is over. */
  private sweep(t: number) {
    for (const r of this.sql.exec<{ code: number }>("DELETE FROM rooms WHERE until <= ? RETURNING code", t)) this.held.delete(r.code);
  }

  /** The address is kept only as a scrambled mark, and only while its rooms are open. */
  private async mark(address: string) {
    let salt = this.ctx.storage.kv.get<string>("salt");
    if (!salt) this.ctx.storage.kv.put("salt", (salt = crypto.randomUUID()));
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(salt + address));
    return [...new Uint8Array(hash, 0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
  }

  /** The number of a new room, or of a refusal. */
  private async make(quick: boolean, whose: string, quicker?: Quicker, like?: Partial<Setup>) {
    const t = Date.now();
    this.sweep(t);
    const { all, own } = this.sql.exec<{ all: number; own: number }>("SELECT COUNT(*) AS 'all', TOTAL(whose = ?) AS own FROM rooms", whose).one();
    if (own >= MaxFromOne) return Refused.limit;
    if (all >= MaxRooms) return Refused.off;
    let code: number;
    do code = 10_000 + (crypto.getRandomValues(new Uint32Array(1))[0]! % 90_000); while (this.row(code));
    // Listed before the room is ready, so two people asking in the same instant get the same room. The second one waits here for it too.
    this.sql.exec("INSERT INTO rooms(code, quick, until, whose) VALUES(?, ?, ?, ?)", code, quick ? 1 : 0, t + Limits.life + 60_000, whose);
    this.held.set(code, [t + Hold]);
    const ready = this.env.ROOM.getByName(String(code), Near).open(String(code), quick, quicker, like);
    this.opening.set(code, ready);
    try { await ready; } catch (e) { this.closed(String(code)); throw e; } finally { this.opening.delete(code); }
    return String(code);
  }

  private row(code: number) {
    return this.sql.exec<Row>("SELECT code, n, players, free, quick, starts FROM rooms WHERE code = ? AND until > ?", code, Date.now()).toArray()[0];
  }

  async open(address: string, quicker?: Quicker) {
    return this.make(false, await this.mark(address), quicker);
  }

  /** `enters` says that the game can go into a race that is on. `like` is how a new room is set up when there is none to go to. */
  async quick(address: string, enters = false, like?: Partial<Setup>, quicker?: Quicker) {
    const whose = await this.mark(address), t = Date.now();
    // Somebody waiting comes before a race that is on. Then the fullest room first: it is more fun, and it leaves fewer rooms running.
    for (const r of this.sql.exec<Row>("SELECT code, n, players, free, quick, starts FROM rooms WHERE quick BETWEEN 1 AND ?3 AND free AND until > ?1 AND (starts = 0 OR starts > ?1 + ?2) ORDER BY quick, players DESC, code", t, TooLate, enters ? 2 : 1).toArray()) {
      const held = (this.held.get(r.code) ?? []).filter((until) => until > t);
      this.held.set(r.code, held);
      if (r.players + held.length >= Limits.seats) continue;
      held.push(t + Hold);
      await this.opening.get(r.code);
      return String(r.code);
    }
    return this.make(true, whose, quicker, like);
  }

  find(code: string) {
    const r = this.row(Number(code));
    return r ? { open: r.free > 0, players: r.players } : null;
  }

  news(code: string, k: News) {
    const id = Number(code), was = this.row(id);
    if (!was || k.n <= was.n) return;
    if (k.players > was.players) this.held.get(id)?.splice(0, k.players - was.players);
    this.sql.exec("UPDATE rooms SET n = ?, players = ?, free = ?, quick = ?, starts = ? WHERE code = ? AND n < ?", k.n, k.players, k.free ? 1 : 0, k.quick, k.starts, id, k.n);
  }

  race(column: "online" | "onlineDone") {
    this.sql.exec(`INSERT INTO days(day, ${column}) VALUES(?, 1) ON CONFLICT(day) DO UPDATE SET ${column} = ${column} + 1`, Tlv.format(Date.now()));
  }

  closed(code: string) {
    this.held.delete(Number(code));
    this.sql.exec("DELETE FROM rooms WHERE code = ?", Number(code));
  }

  figures() {
    this.sweep(Date.now());
    const now = this.sql.exec<{ rooms: number; inRooms: number }>("SELECT COUNT(*) AS rooms, TOTAL(players) AS inRooms FROM rooms").one();
    const sums = this.sql.exec<{ online: number; onlineDone: number }>("SELECT TOTAL(online) AS online, TOTAL(onlineDone) AS onlineDone FROM days").one();
    return { ...now, ...sums, days: this.sql.exec<{ day: string; online: number; onlineDone: number }>("SELECT * FROM days ORDER BY day DESC LIMIT 60").toArray() };
  }
}
