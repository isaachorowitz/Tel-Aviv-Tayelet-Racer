// The loading screen. The page runs this file before its first check, so a browser that cannot play sees the same screen.
// The same English for every language: the game itself is in English. build.sh puts the pictures and the type into shell/.
{   // the page's own scripts share the outer names
const room = new URLSearchParams(location.search).get("room") || "", invited = /^[1-9]\d{4}$/.test(room);
const coarse = matchMedia("(pointer: coarse)").matches;
const playLabel = coarse ? "Tap to Play" : "Click to Play";
window.ueStrings = window.ueStrings || {};
window.ueStrings[(navigator.language || "en").toLowerCase().split("-")[0]] = {
  "Ready: click to play": invited ? "Join the Race" : playLabel, "Ready: preparing shaders...": "Almost ready...", "Get the downloadable version": "Download for Mac",
};
// own.py places the stylesheet in the head before the stock cover can paint.
const at = (id) => document.getElementById(id), cover = () => document.body.dataset.cover || "";
at("shell").innerHTML = '<div class="name"><p><span>Tel Aviv</span><span lang="he" dir="rtl">טיילת תל אביב</span></p><b>Tayelet Racer</b><svg viewBox="0 0 340 22" preserveAspectRatio="none" aria-hidden="true"><path stroke="#ff5b38" d="M0 5q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/><path stroke="#ffc93c" d="M0 11q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/><path stroke="#25c2b5" d="M0 17q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/></svg></div>'
  + '<div class="wait"><div class="load" role="progressbar" aria-label="Downloading the game" aria-valuemin="0" aria-valuemax="100"><i></i></div><p class="count"><span></span><span></span></p></div>'
  + '<div class="below"><p class="invite" role="status" hidden></p><dl class="keys"><div><dt><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd></dt><dd>Drive</dd></div><div><dt><kbd>Space</kbd></dt><dd>Drift</dd></div><div><dt><kbd>E</kbd></dt><dd>Use Item</dd></div></dl></div>'
  + '<figure class="food" hidden><img width="112" height="112" alt=""><figcaption><span lang="he" dir="rtl"></span><b></b><em></em></figcaption></figure>';

// Who built it, on every screen. The game listens to the keys, so the link stays out of their way and never takes them.
const credit = document.createElement("a"); credit.id = "credit"; credit.href = "https://ziplyne.agency/"; credit.target = "_blank"; credit.rel = "noopener"; credit.tabIndex = -1;
credit.innerHTML = 'Built by <img src="shell/ziplyne.webp" width="480" height="109" alt="ZipLyne">';
for (const e of ["pointerdown", "pointerup", "mousedown", "mouseup"]) credit.addEventListener(e, (x) => { x.stopPropagation(); if (e === "mousedown") x.preventDefault(); });
document.body.append(credit);

// Retry keeps the exact URL. Sharing uses the short invitation, without diagnostic flags.
function shareRace() {
  const button = document.createElement("button");
  const race = new URLSearchParams();
  const query = new URLSearchParams(location.search);
  for (const key of ["challenge", "office", "course", "items"]) {
    if (query.has(key)) race.set(key, query.get(key));
  }
  const path = invited ? `/r/${room}` : room === "new" ? "/play/?room=new" : race.size ? `/play/?${race}` : "/";
  const url = new URL(path, location.href).href;
  button.type = "button";
  button.textContent = navigator.share ? "Send to My Computer" : "Copy Link";
  button.addEventListener("click", async event => {
    event.stopPropagation();
    if (navigator.share) {
      try { await navigator.share({ title: document.title, url }); return; }
      catch (error) { if (error.name === "AbortError") return; }
    }
    try { await navigator.clipboard.writeText(url); button.textContent = "Link Copied"; }
    catch {
      const link = document.createElement("span");
      link.className = "copy-link";
      link.textContent = url;
      button.replaceWith(link);
    }
  });
  return button;
}
const retry = at("reload");
retry.removeAttribute("data-i18n");
retry.textContent = "Try Again";
retry.parentElement.prepend(retry, shareRace());
const slow = document.createElement("div");
slow.className = "slow";
slow.hidden = true;
slow.innerHTML = '<button type="button">Try Again</button>';
slow.firstChild.onclick = () => location.reload();
slow.append(shareRace());
document.querySelector("#shell .wait").append(slow);
if (coarse) document.querySelector("#shell .keys").replaceWith(Object.assign(document.createElement("p"), {
  className: "gesture", textContent: "Slide up on Gas to drift"
}));
if (coarse || navigator.maxTouchPoints > 0) {
  const controls = document.createElement("script");
  controls.src = "shell/touch.js";
  controls.onerror = () => {
    if (coarse) {
      const issue = document.createElement("div");
      issue.id = "controls-error";
      issue.innerHTML = '<span role="alert">Touch controls couldn’t load.</span><button type="button">Try Again</button>';
      issue.lastChild.onclick = () => location.reload();
      issue.append(shareRace());
      document.body.append(issue);
    }
  };
  document.head.append(controls);
}

// The game can start before its last files are in, and then its first picture is a blur with no light from the sky. So the button waits for them,
// and for the moment it takes to put them on the screen. The files a race needs are asked for after that: together they would hold each other up.
document.querySelector('meta[name="ue-ready"]').content = "game";
(() => {
  let started = 0, inAt = 0, open = false, later = null; const send = window.ServiceWorker && ServiceWorker.prototype.postMessage;
  if (send) ServiceWorker.prototype.postMessage = function (m, ...rest) { if (!open && m && m.type === "prefetch-late") later = () => send.call(this, m, ...rest); else send.call(this, m, ...rest); };
  window.addEventListener("ue-ready", () => { started = started || performance.now(); });
  const timer = setInterval(() => {
    // Files kept from an earlier visit are not counted. So there is nothing to wait for if none came over the line, or no more are coming.
    if (/failed|ended/.test(cover())) { clearInterval(timer); return; }
    if (!started || (coarse && !window.tayeletTouch)) return;
    const d = window.ueBootDownload, now = performance.now();
    if (!d || !d.total || d.bytes >= .999 * d.total || !d.netBytes || now - Math.max(d.at, started) > 8000) inAt = inAt || now;
    // On a very slow line the page opens by itself, a minute after the game has started.
    if (!(inAt && now - Math.max(inAt, started) >= 700) && now - started < 60000) return;
    clearInterval(timer); open = true; window.ue.gameReady(); if (later) later();
  }, 100);
})();

// Count actual bytes. A slow connection can keep loading while the player decides.
(() => {
  const bar = document.querySelector("#shell .load"), fill = bar.firstChild, [words, left] = document.querySelectorAll("#shell .count span"), mb = (n) => Math.round(n / 1e6);
  let rate = 0, last = null, began = performance.now(), changed = began, bytes = 0;
  const timer = setInterval(() => {
    if (/click|lifted|ended|failed/.test(cover())) {
      slow.hidden = true;
      if (cover() === "click") { words.textContent = playLabel; left.textContent = ""; }
      clearInterval(timer);
      return;
    }
    const d = window.ueBootDownload, now = performance.now();
    if (document.hidden || at("cover").classList.contains("gate")) { began = changed = now; return; }
    if (d && d.bytes !== bytes) { changed = now; bytes = d.bytes; }
    const stalled = now - changed >= 20000;
    slow.hidden = !stalled && now - began < 45000 && navigator.onLine !== false;
    let say = "Loading", rest = "";
    if (d && d.total > 0 && d.bytes < d.total) {
      if (last && now - last.at >= 1000) { const r = (d.bytes - last.bytes) / (now - last.at); rate = rate ? rate * .8 + r * .2 : r; last = { at: now, bytes: d.bytes }; } else if (!last) last = { at: now, bytes: d.bytes };
      // Files that are already in this browser go by too fast to count.
      if (d.netBytes > 0) { say = `${mb(d.bytes)} of ${mb(d.total)} MB`; const s = (d.total - d.bytes) / rate / 1000; if (rate > 0 && now - d.since > 4000 && s < 3600) rest = s > 90 ? `${Math.round(s / 60)} min left` : `${Math.max(5, Math.ceil(s / 5) * 5)} s left`; }
    } else if (d && d.total > 0) say = "Starting the game";
    if (d && d.total > 0) {
      const percent = Math.min(100, d.bytes / d.total * 100);
      fill.style.width = percent.toFixed(1) + "%";
      bar.setAttribute("aria-valuenow", Math.floor(percent));
    }
    if (navigator.onLine === false) { say = "You’re offline. Reconnect to retry."; rest = ""; }
    else if (stalled) { say = "Still loading. Wait or try again."; rest = ""; }
    words.textContent = say; left.textContent = rest;
  }, 250);
})();

// Somebody who followed a friend's link sees that the friend is there. The game itself does the joining.
if (invited || room === "new") {
  const line = document.querySelector("#shell .invite"), say = (t) => { line.textContent = t; line.hidden = false; };
  if (!invited) say("Your race opens when the game starts"); else {
    say("You’re invited to a race");
    const look = () => fetch(`/api/rooms/${room}?v=2`, {signal: AbortSignal.timeout(10000)}).then(async (r) => {
      if (r.status === 404) { clearInterval(again); Object.values(window.ueStrings)[0]["Ready: click to play"] = playLabel; if (cover() === "click") at("progress-text").textContent = playLabel; return say("This race has closed"); }
      const n = r.ok ? (await r.json()).players : 0; if (n > 0) say(n === 1 ? "1 person is waiting for you" : `${n} people are waiting for you`);
    }).catch(() => {});
    let checks = 1;
    const again = setInterval(() => {
      if (/lifted|ended|failed/.test(cover()) || checks >= 30) clearInterval(again);
      else if (!document.hidden) { ++checks; look(); }
    }, 20000);
    look();
  }
}

// One thing to throw at a time, in a new order each visit.
const food = document.createElement("script"); food.src = "shell/items.js";
food.onload = () => {
  const card = document.querySelector("#shell .food"), img = card.querySelector("img"), [he, en, does] = card.querySelectorAll("figcaption > *"), list = window.food.map((f) => [Math.random(), f]).sort((a, b) => a[0] - b[0]).map((x) => x[1]); let i = 0;
  const next = async () => {
    if (/lifted|ended|failed/.test(cover())) return;
    const [name, hebrew, what, file] = list[i++ % list.length], ready = new Image(); ready.src = `shell/${file}.png`; await ready.decode().catch(() => {});
    card.classList.add("off"); setTimeout(() => { img.src = ready.src; he.textContent = hebrew; en.textContent = name; does.textContent = what; card.hidden = false; requestAnimationFrame(() => card.classList.remove("off")); }, card.hidden ? 0 : 220);
    setTimeout(next, 4500);
  };
  next();
};
document.head.append(food);
}
