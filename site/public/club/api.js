export const key = "tayelet.club.token";
export function token() {
  try { return localStorage.getItem(key); }
  catch { return null; }
}

export function remember(value) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {
    throw new Error("Allow site storage to keep your profile on this device.");
  }
}

export async function request(path, {body, auth = false, signal} = {}) {
  const dashboard = path === "stats";
  const headers = {Accept:"application/json"};
  const bearer = auth && !dashboard && token();
  if (bearer) headers.Authorization = "Bearer " + bearer;
  if (body) headers["Content-Type"] = "application/json";
  const timeout = AbortSignal.timeout(12000);
  const response = await fetch(dashboard ? "/stats/club" : "/api/club/" + path, {
    method: body ? "POST" : "GET", body: JSON.stringify(body), headers,
    redirect:"manual", cache:"no-store", credentials:"same-origin",
    signal: signal ? AbortSignal.any([signal,timeout]) : timeout,
  });
  const json = response.headers.get("content-type")?.includes("application/json");
  if (dashboard && (!json || !response.ok)) throw new Error("Sign in with sponsor access, then try again.");
  if (!response.ok) {
    const status = response.status;
    if (status === 401 && bearer && token() === bearer) remember(null);
    const hint = {
      claim:"Get a new code on the other device and try again.",
      join:"Check the private invite code with the organizer.",
      profile:"Use up to 16 letters, digits, spaces or underscores.",
      office:"Use up to 16 letters, digits, spaces or underscores.",
      friend:"Enter another racer’s 16-character player ID.",
    }[path];
    if (status === 401) throw new Error("This device is signed out. Link it from your profile.");
    if (status === 429) throw new Error("Too many requests. Try again in a minute.");
    if (status === 409) throw new Error(path === "friend" ? "Remove a friend before adding another." : "Tournament limit reached. Try another tournament.");
    if (status === 404 && path.startsWith("challenge/")) throw new Error("This challenge expired or no longer exists.");
    if (path.startsWith("office/") && [403,404].includes(status)) throw new Error("Join this tournament with its private invite code first.");
    if (hint && [400,404].includes(status)) throw new Error(hint);
    throw new Error("Race Club is unavailable. Try again shortly.");
  }
  if (!json) throw new Error("Race Club couldn’t read the results. Try again.");
  return response.json();
}
