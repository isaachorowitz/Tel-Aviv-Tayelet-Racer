import { Near, Refused, Version, type Quicker } from "./room";

const Id = /^[0-9a-f]{32}$/, Home = /^https?:\/\/tayelet\.ziplyne\.agency$/;
const local = (env: Env) => (env as { LOCAL?: string }).LOCAL === "yes";
export const lobby = (env: Env) => env.LOBBY.getByName("all", Near);

/** One home or office. An IPv6 network gives each computer a new address every day, so there its first half stands for all of them. */
function address(r: Request, env: Env) {
  const a = (local(env) && r.headers.get("X-Test-Address")) || r.headers.get("CF-Connecting-IP") || "local";
  return a.includes(":") ? a.split("::")[0]!.split(":").slice(0, 4).join(":") : a;
}
/** Only our own page may ask. Another website cannot leave the Origin header out. The Mac game leaves it out of requests, and its sockets always name this site with http. */
function ours(r: Request, env: Env) {
  const from = r.headers.get("Origin");
  return !from || Home.test(from) || (local(env) && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(from));
}

const Status = { [Refused.old]: 426, [Refused.full]: 409, [Refused.none]: 404, [Refused.off]: 503, [Refused.limit]: 429 } as Record<number, number>;
const json = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
const no = (why: number) => json({ refused: why }, Status[why]);
/** A game can read why it was turned away only from a connection that opened, so this one opens and closes at once. */
function shut(why: number) {
  const { 0: theirs, 1: mine } = new WebSocketPair();
  mine.accept();
  mine.close(why);
  return new Response(null, { status: 101, webSocket: theirs });
}

/** What the player had chosen in the menu. The room checks the numbers. */
function like(q: URLSearchParams) {
  const n = (k: string) => (/^\d$/.test(q.get(k) ?? "") ? Number(q.get(k)) : undefined), yes = (k: string) => (n(k) === undefined ? undefined : n(k) === 1);
  return { course: n("course"), balagan: yes("balagan"), sunset: yes("sunset"), level: n("level") };
}

/** Whether a room is there, for the invite link. */
export async function look(code: string, request: Request, env: Env) {
  if (env.ROOMS !== "on") return null;
  // Too many look-ups from one address: the game itself will say whether the room is there.
  if (!(await env.JOINS.limit({ key: address(request, env) })).success) return { open: true, players: 1 };
  return lobby(env).find(code);
}

export async function rooms(request: Request, env: Env, path: string) {
  const url = new URL(request.url), who = address(request, env), [, code, ws] = /^\/api\/rooms\/([1-9]\d{4})(\/ws)?$/.exec(path) ?? [];
  if (!ours(request, env)) return json({ error: "Not from here" }, 403);
  if (path === "/api/rooms" || path === "/api/rooms/quick") {
    if (request.method !== "POST") return new Response(null, { status: 405, headers: { Allow: "POST" } });
    if (env.ROOMS !== "on") return no(Refused.off);
    if (Number(request.headers.get("Content-Length") ?? 9999) > 300) return json({ error: "Too long" }, 413);
    if (!(await env.OPENS.limit({ key: who })).success) return no(Refused.limit);
    const b = (await request.json().catch(() => null)) as { v?: unknown; quicker?: Quicker } | null;
    if (typeof b?.v !== "number") return json({ error: "Bad request" }, 400);
    if (b.v !== Version) return no(Refused.old);
    const made = path === "/api/rooms" ? await lobby(env).open(who, local(env) ? b.quicker : undefined) : await lobby(env).quick(who, url.searchParams.get("enter") === "1", like(url.searchParams), local(env) ? b.quicker : undefined);
    return typeof made === "string" ? json({ code: made }) : no(made);
  }
  if (!code) return json({ error: "Not found" }, 404);
  if (request.method !== "GET") return new Response(null, { status: 405, headers: { Allow: "GET" } });
  const refuse = ws ? shut : no, q = url.searchParams;
  if (ws && request.headers.get("Upgrade")?.toLowerCase() !== "websocket") return new Response(null, { status: 426, headers: { Upgrade: "websocket" } });
  if (ws && (!Id.test(q.get("id") ?? "") || url.search.length > 300)) return json({ error: "Bad request" }, 400);
  if (env.ROOMS !== "on") return refuse(Refused.off);
  if (q.get("v") !== String(Version)) return refuse(Refused.old);
  if (!(await env.JOINS.limit({ key: who })).success) return refuse(Refused.limit);
  // The lobby is asked first, so trying numbers never wakes or makes a room.
  const room = await lobby(env).find(code);
  if (!room) return refuse(Refused.none);
  if (!ws) return json(room);
  const answer = await env.ROOM.getByName(code, Near).fetch(request);
  const why = Number(answer.headers.get("X-Refused"));
  return why ? shut(why) : answer;
}
