"use strict";
// Loading pages and spectators only read totals. The running game supplies
// state to this same scheduler, so there is never a second heartbeat loop.
(() => {
  const full = document.currentScript?.hasAttribute("data-full-game");
  const quick = !!document.getElementById("garage");
  const label = document.getElementById("audience") || document.createElement("output");
  if (!label.isConnected) {
    label.id = "audience";
    document.body.append(label);
  }
  if (full) label.className = "game-audience";
  label.title = "Counts anonymous player IDs. One person can play on multiple devices.";
  const key = "tayelet.player.id";
  const enabled = !new URLSearchParams(location.search).has("nocount");
  const web = enabled && location.hostname === "tayelet.ziplyne.agency";
  let last, due = 0, timer, busy = false, misses = 0, first = true, away = false;
  let game, pending, event = "", earliest = 0;
  const format = n => n.toLocaleString("en-US");
  function render(stale) {
    label.textContent = last
      ? format(last.players) + (last.capped ? "+" : "") +
        (last.players === 1 ? " player all time · " : " players all time · ") +
        (stale ? "Last known" : format(last.now) + " online")
      : stale ? "Player count unavailable" : "Counting players…";
    label.dataset.state = stale ? "stale" : last ? "ready" : "loading";
  }
  function player(seed) {
    try {
      const id = localStorage.getItem(key);
      if (/^[a-f0-9]{32}$/.test(id)) return id;
      const value = seed || crypto.randomUUID().replaceAll("-", "");
      localStorage.setItem(key, value);
      return value;
    } catch { return seed || null; }
  }
  window.tayeletPlayer = player;
  if (full) window.tayeletBeat = body => {
    if (!web) return;
    game = { id: player(body.id), os: "web", s: body.s };
    if (body.e) event = body.e;
    poll();
  };
  window.quickAudience = (nonce, data) => {
    if (pending && pending.nonce === nonce) pending.resolve(data);
  };
  async function sample(signal) {
    const native = window.webkit?.messageHandlers?.quick || window.QuickAndroid;
    const state = quick && !document.getElementById("hud").hidden ? "race" : "menu";
    if (enabled && quick && native) {
      const nonce = crypto.randomUUID();
      return new Promise((resolve, reject) => {
        pending = { nonce, resolve };
        signal.addEventListener("abort", () => reject(new Error("timeout")), { once:true });
        if (window.QuickAndroid) native.audience(nonce, state);
        else native.postMessage({ type:"audience", data:nonce, state });
      });
    }
    // Unreal can exit while the page stays open on its end card.
    if (full && /^(ended|failed)$/.test(document.body.dataset.cover)) {
      game = undefined;
      event = "";
    }
    const id = quick && web && player();
    const beat = game || (id && { id, os:"web", s:state });
    if (beat) {
      const body = JSON.stringify({ ...beat, e:first ? "open" : event });
      event = "";
      first = false;
      earliest = Date.now() + 5000;
      const reply = await fetch("/api/beat", {
        signal, method:"POST", headers:{"Content-Type":"application/json"}, body
      });
      return reply.ok ? reply.json() : null;
    }
    const reply = await fetch("/api/audience", { signal });
    return reply.ok ? reply.json() : null;
  }
  async function poll() {
    clearTimeout(timer);
    if (busy || away || document.hidden) return;
    const at = event && !misses ? earliest : due;
    if (at > Date.now()) {
      timer = setTimeout(poll, at - Date.now());
      return;
    }
    busy = true;
    const stop = new AbortController();
    const timeout = setTimeout(() => stop.abort(), 10000);
    let seconds;
    try {
      const data = await sample(stop.signal);
      seconds = Number.isFinite(data?.next) ? Math.min(3600, Math.max(60, data.next)) : 60;
      if (![data?.players, data?.now].every(n => Number.isSafeInteger(n) && n >= 0) ||
          typeof data.capped !== "boolean") throw new Error("unavailable");
      last = data;
      misses = 0;
      render(false);
    } catch {
      render(true);
      misses = Math.min(6, misses + 1);
      seconds = Math.max(seconds || 0, Math.min(3600, 60 * 2 ** misses));
    } finally {
      pending = undefined;
      clearTimeout(timeout);
      busy = false;
      due = Date.now() + seconds * 1000;
      poll();
    }
  }
  render(false);
  document.addEventListener("visibilitychange", poll);
  window.addEventListener("pageshow", () => { away = false; poll(); });
  window.addEventListener("pagehide", () => { away = true; clearTimeout(timer); });
  poll();
})();
