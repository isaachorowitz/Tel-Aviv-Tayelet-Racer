import { createRemoteJWKSet, jwtVerify } from "jose";
import stats from "./stats.html";
import { front, home, phone } from "./device";
import { play } from "./play";
import { invite } from "./invite";
import { lobby, rooms } from "./rooms";
import { club, clubReport } from "./club";
export { Club } from "./club";
export { Counter } from "./counter";
export { Lobby } from "./lobby";
export { Room } from "./room";

const Id = /^[0-9a-f]{32}$/;
const Events = ["", "open", "start", "finish"] as const;
const Off = { available: false, next: 3600 };

function json(body: unknown, init: ResponseInit = {}) {
  return Response.json(body, { ...init, headers: { "Cache-Control": "no-store", ...init.headers } });
}
const counter = (env: Env) => env.COUNTER.getByName("all");
const address = (r: Request) => r.headers.get("CF-Connecting-IP") ?? "local";

async function beat(request: Request, env: Env) {
  if (request.method !== "POST") return json({ error: "POST only" }, { status: 405, headers: { Allow: "POST" } });
  if (env.COUNT !== "on") return json(Off);
  if (Number(request.headers.get("Content-Length") ?? 9999) > 300) return json({ error: "Too long" }, { status: 413 });
  if (!(await env.BEATS.limit({ key: address(request) })).success) return json({ error: "Too many" }, { status: 429 });
  const b = (await request.json().catch(() => null)) as Record<string, unknown> | null;
  const event = Events.find((e) => e === b?.e);
  if (typeof b?.id !== "string" || !Id.test(b.id) || event === undefined) return json({ error: "Bad beat" }, { status: 400 });
  const os = b.os === "web" || b.os === "ios" || b.os === "android" ? b.os : "mac";
  return json(await counter(env).beat(b.id, os, b.s === "race", event));
}

/** How many are playing, for the public page. One answer is shared by everyone for 15 seconds. */
async function now(request: Request, env: Env, ctx: ExecutionContext, audience: boolean) {
  if (request.method !== "GET") return json({ error: "GET only" }, { status: 405, headers: { Allow: "GET" } });
  if (env.COUNT !== "on") return audience ? json(Off, { status: 503 }) : json({ now: 0 });
  const key = new Request(new URL(audience ? "/api/audience" : "/api/now", request.url));
  const kept = await caches.default.match(key);
  if (kept) return kept;
  if (!(await env.BEATS.limit({ key: address(request) })).success) return json({ error: "Too many" }, { status: 429 });
  const answer = json(audience ? await counter(env).audience() : { now: await counter(env).now() }, { headers: { "Cache-Control": "public, max-age=15" } });
  ctx.waitUntil(caches.default.put(key, answer.clone()));
  return answer;
}

async function download(request: Request, env: Env, ctx: ExecutionContext) {
  if (request.method === "GET" && env.COUNT === "on" && (await env.DOWNLOADS.limit({ key: address(request) })).success)
    ctx.waitUntil(counter(env).download().catch(() => {}));
  return new Response(null, { status: 302, headers: { Location: env.FILE, "Cache-Control": "no-store" } });
}

let keys: ReturnType<typeof createRemoteJWKSet> | undefined;
/** Cloudflare Access signs every request it lets through. Checked here too, so a routing mistake cannot open the page. */
async function signedIn(request: Request, env: Env) {
  const token = request.headers.get("Cf-Access-Jwt-Assertion");
  if (!token || !env.ACCESS_TEAM || !env.ACCESS_AUD) return false;
  keys ??= createRemoteJWKSet(new URL(`https://${env.ACCESS_TEAM}/cdn-cgi/access/certs`));
  return jwtVerify(token, keys, { issuer: `https://${env.ACCESS_TEAM}`, audience: env.ACCESS_AUD }).then(() => true, () => false);
}

async function figures(request: Request, env: Env, path: string) {
  // LOCAL exists only in .dev.vars, which is never deployed, for looking at the page on this machine.
  const local = (env as { LOCAL?: string }).LOCAL === "yes";
  if (!local && !(await signedIn(request, env))) return new Response("Sign in needed", { status: 403, headers: { "Cache-Control": "no-store" } });
  if (path === "/stats/club") return clubReport(request, env);
  if (path === "/stats/data") {
    const [all, online] = await Promise.all([counter(env).figures(), lobby(env).figures()]), days = new Map(online.days.map((d) => [d.day, d]));
    return json({ ...all, ...online, days: all.days.map((d) => ({ online: 0, onlineDone: 0, ...d, ...days.get(d.day as string) })) });
  }
  if (path !== "/stats") return new Response("Not found", { status: 404 });
  return new Response(stats, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer" } });
}

export default {
  async fetch(request, env, ctx) {
    const path = new URL(request.url).pathname.replace(/(.)\/$/, "$1");
    if (path.startsWith("/api/club/")) return club(request, env, path.slice("/api/club/".length));
    if (path === "/api/beat") return beat(request, env);
    if (path === "/api/now" || path === "/api/audience") return now(request, env, ctx, path === "/api/audience");
    if (path === "/download") return download(request, env, ctx);
    if (path === "/api/rooms" || path.startsWith("/api/rooms/")) return rooms(request, env, path);
    if (path === "/r" || path.startsWith("/r/")) return invite(request, env, path);
    // A phone opening the full game gets the page that sends it to a computer, with the same link.
    if ((path === "/play" || path === "/play/index.html") && phone(request)) return front(request, env);
    if (path === "/play" || path.startsWith("/play/")) return play(request, env);
    if (path === "/stats" || path.startsWith("/stats/")) return figures(request, env, path);
    if (path === "/" || path === "/index.html") return front(request, env);
    if (path === "/quick" || path === "/quick/index.html") return phone(request) ? env.ASSETS.fetch(request) : home(request);
    if (path === "/phone" || path === "/phone/index.html") return home(request);
    if (path.startsWith("/api")) return json({ error: "Not found" }, { status: 404 });
    return env.ASSETS.fetch(request);
  },
} satisfies ExportedHandler<Env>;
