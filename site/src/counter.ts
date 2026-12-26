import { DurableObject } from "cloudflare:workers";

type Event = "" | "open" | "start" | "finish";
/** Last heard from (ms), racing, the day already counted for this player, and the interval they were given (s). */
type Live = { at: number; race: boolean; day: string; every: number };
const MaxPlayers = 2_000_000;
/** Saved in one row, which holds two megabytes at most. */
const MaxKept = 12_000;

/** The calendar day in Tel Aviv. */
export const Tlv = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jerusalem", year: "numeric", month: "2-digit", day: "2-digit" });

/** One object holds every number. Players are random ids made on their own computer; nothing else about them is kept. */
export class Counter extends DurableObject<Env> {
  private live = new Map<string, Live>();
  // Each reporting interval has its own expiry order. A new 60s player can
  // expire before an older 300s player. Within a queue the oldest is first.
  private byInterval = new Map<number, Set<string>>();
  private kept = 0;
  private peak = { day: "", n: 0 };
  private sql = this.ctx.storage.sql;

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS players(id TEXT PRIMARY KEY, first TEXT NOT NULL, last TEXT NOT NULL, os TEXT NOT NULL) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS days(day TEXT PRIMARY KEY, players INTEGER NOT NULL DEFAULT 0, new INTEGER NOT NULL DEFAULT 0, opens INTEGER NOT NULL DEFAULT 0,
        starts INTEGER NOT NULL DEFAULT 0, finishes INTEGER NOT NULL DEFAULT 0, downloads INTEGER NOT NULL DEFAULT 0, peak INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;`);
    const was = this.ctx.storage.kv.get<[string, Live][]>("live");
    // Older snapshots kept first-seen order, even when a player returned.
    if (was) for (const [id, player] of was.sort((a,b) => a[1].at - b[1].at)) this.touch(id, player);
  }

  /** Busy days ask each game less often, so the cost stays level. */
  private every() {
    return this.live.size < 2_000 ? 60 : this.live.size < 10_000 ? 120 : 300;
  }

  private touch(id: string, player: Live) {
    const old = this.live.get(id);
    if (old) {
      this.byInterval.get(old.every)!.delete(id);
      this.live.delete(id);
    }
    this.live.set(id, player);
    let queue = this.byInterval.get(player.every);
    if (!queue) this.byInterval.set(player.every, queue = new Set());
    queue.add(id);
  }

  private sweep(t: number) {
    for (const [every, queue] of this.byInterval) {
      for (const id of queue) {
        if (t - this.live.get(id)!.at <= every * 2500) break;
        queue.delete(id);
        this.live.delete(id);
      }
    }
  }

  private add(day: string, column: "players" | "new" | "opens" | "starts" | "finishes" | "downloads") {
    this.sql.exec(`INSERT INTO days(day, ${column}) VALUES(?, 1) ON CONFLICT(day) DO UPDATE SET ${column} = ${column} + 1`, day);
  }

  beat(id: string, os: "mac" | "web" | "ios" | "android", race: boolean, event: Event) {
    const t = Date.now(), day = Tlv.format(t);
    this.sweep(t);
    const before = this.live.get(id);
    if (before?.day !== day) {
      const row = this.sql.exec<{ last: string }>("SELECT last FROM players WHERE id = ?", id).toArray()[0];
      if (row && row.last !== day) {
        this.sql.exec("UPDATE players SET last = ?, os = ? WHERE id = ?", day, os, id);
        this.add(day, "players");
      } else if (!row && this.total() < MaxPlayers) {
        this.sql.exec("INSERT INTO players(id, first, last, os) VALUES(?, ?, ?, ?)", id, day, day, os);
        this.ctx.storage.kv.put("total", this.total() + 1);
        this.add(day, "players");
        this.add(day, "new");
      }
    }
    // The game sends each event once; five seconds is the least it leaves between two of them.
    if (event && !(before && t - before.at < 2_000)) this.add(day, event === "open" ? "opens" : event === "start" ? "starts" : "finishes");
    const every = this.every();
    this.touch(id, { at: t, race, day, every });
    this.mark(day);
    this.keep(t);
    return { ...this.publicTotals(), next: every };
  }

  private mark(day: string) {
    if (this.peak.day !== day) this.peak = { day, n: this.sql.exec<{ peak: number }>("SELECT peak FROM days WHERE day = ?", day).toArray()[0]?.peak ?? 0 };
    if (this.live.size <= this.peak.n) return;
    this.peak.n = this.live.size;
    this.sql.exec("INSERT INTO days(day, peak) VALUES(?, ?) ON CONFLICT(day) DO UPDATE SET peak = excluded.peak", day, this.peak.n);
  }

  /** The object can be put to sleep between beats, so who is playing is saved: every time while quiet, every 15 seconds when busy. */
  private keep(t: number) {
    if (this.live.size > 50 && t - this.kept < 15_000) return;
    this.kept = t;
    this.ctx.storage.kv.put("live", [...this.live].slice(-MaxKept));
  }

  private total() {
    return this.ctx.storage.kv.get<number>("total") ?? 0;
  }

  private publicTotals() {
    const players = this.total();
    // Once storage stops admitting new IDs the recorded value is a lower bound.
    return { now: this.live.size, players, capped: players >= MaxPlayers };
  }

  audience() {
    this.sweep(Date.now());
    return this.publicTotals();
  }

  now() {
    this.sweep(Date.now());
    return this.live.size;
  }

  download() {
    this.add(Tlv.format(Date.now()), "downloads");
  }

  figures() {
    this.sweep(Date.now());
    const sums = this.sql.exec("SELECT TOTAL(opens) opens, TOTAL(starts) starts, TOTAL(finishes) finishes, TOTAL(downloads) downloads, MAX(peak) peak FROM days").one();
    const today = Tlv.format(Date.now());
    return {
      ...this.publicTotals(), racing: [...this.live.values()].filter((p) => p.race).length, ...sums, today,
      days: this.sql.exec("SELECT * FROM days ORDER BY day DESC LIMIT 60").toArray(),
    };
  }
}
