// The loading screen. The page runs this file before its first check, so a browser that cannot play sees the same screen.
// The same English for every language: the game itself is in English. build.sh puts the pictures and the type into shell/.
{   // the page's own scripts share the outer names
const room = new URLSearchParams(location.search).get("room") || "", invited = /^[1-9]\d{4}$/.test(room);
window.ueStrings = window.ueStrings || {};
window.ueStrings[(navigator.language || "en").toLowerCase().split("-")[0]] = {
  "Ready: click to play": invited ? "Join the Race" : "Click to Play", "Ready: preparing shaders...": "Almost ready...", "Get the downloadable version": "Download for Mac",
};
const look = document.createElement("link"); look.rel = "stylesheet"; look.href = "shell/cover.css"; document.head.append(look);
document.documentElement.style.visibility = "hidden"; look.onload = look.onerror = () => { document.documentElement.style.visibility = ""; };   // nothing is shown before it has its looks
const at = (id) => document.getElementById(id), cover = () => document.body.dataset.cover || "";
at("shell").innerHTML = '<div class="name"><p><span>Tel Aviv</span><span lang="he" dir="rtl">טיילת תל אביב</span></p><b>Tayelet Racer</b><svg viewBox="0 0 340 22" preserveAspectRatio="none" aria-hidden="true"><path stroke="#ff5b38" d="M0 5q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/><path stroke="#ffc93c" d="M0 11q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/><path stroke="#25c2b5" d="M0 17q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/></svg></div>'
  + '<div class="wait"><div class="load" role="progressbar" aria-label="Loading" aria-valuemin="0" aria-valuemax="100"><i></i></div><p class="count"><span></span><span></span></p></div>'
  + '<div class="below"><p class="invite" role="status" hidden></p><dl class="keys"><div><dt><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd></dt><dd>Drive</dd></div><div><dt><kbd>Space</kbd></dt><dd>Drift</dd></div><div><dt><kbd>E</kbd></dt><dd>Use Item</dd></div></dl></div>'
  + '<figure class="food" hidden><img width="112" height="112" alt=""><figcaption><span lang="he" dir="rtl"></span><b></b><em></em></figcaption></figure>';

// Who built it, on every screen. The game listens to the keys, so the link stays out of their way and never takes them.
const credit = document.createElement("a"); credit.id = "credit"; credit.href = "https://ziplyne.agency/"; credit.target = "_blank"; credit.rel = "noopener"; credit.tabIndex = -1;
credit.innerHTML = 'Built by <img src="shell/ziplyne.webp" width="480" height="109" alt="ZipLyne">';
for (const e of ["pointerdown", "pointerup", "mousedown", "mouseup"]) credit.addEventListener(e, (x) => { x.stopPropagation(); if (e === "mousedown") x.preventDefault(); });
document.body.append(credit);

// The game can start before its last files are in, and then its first picture is a blur with no light from the sky. So the button waits for them,
// and for the moment it takes to put them on the screen. The files a race needs are asked for after that: together they would hold each other up.
document.querySelector('meta[name="ue-ready"]').content = "game";
(() => {
  let started = 0, inAt = 0, open = false, later = null; const send = window.ServiceWorker && ServiceWorker.prototype.postMessage;
  if (send) ServiceWorker.prototype.postMessage = function (m, ...rest) { if (!open && m && m.type === "prefetch-late") later = () => send.call(this, m, ...rest); else send.call(this, m, ...rest); };
  window.addEventListener("ue-ready", () => { started = started || performance.now(); });
  const timer = setInterval(() => {
    // Files kept from an earlier visit are not counted. So there is nothing to wait for if none came over the line, or no more are coming.
    const d = window.ueBootDownload, now = performance.now(); if (!started) return; if (!d || !d.total || d.bytes >= .999 * d.total || !d.netBytes || now - Math.max(d.at, started) > 8000) inAt = inAt || now;
    // On a very slow line the page opens by itself, a minute after the game has started.
    if (!(inAt && now - Math.max(inAt, started) >= 700) && now - started < 60000) return;
    clearInterval(timer); open = true; window.ue.gameReady(); if (later) later();
  }, 100);
})();

// The bar follows the bytes, which are nearly all of the wait. The last part is the game starting, which cannot be counted: it closes in on the end and never claims to be there.
(() => {
  const bar = document.querySelector("#shell .load"), fill = bar.firstChild, [words, left] = document.querySelectorAll("#shell .count span"), mb = (n) => Math.round(n / 1e6);
  let shown = 0, inAt = 0, rate = 0, last = null;
  const timer = setInterval(() => {
    if (/click|lifted|ended/.test(cover())) { clearInterval(timer); return; }
    const d = window.ueBootDownload, now = performance.now(); let to, say = "Loading", rest = "";
    if (d && d.total > 0 && d.bytes < .999 * d.total) {
      if (last && now - last.at >= 1000) { const r = (d.bytes - last.bytes) / (now - last.at); rate = rate ? rate * .8 + r * .2 : r; last = { at: now, bytes: d.bytes }; } else if (!last) last = { at: now, bytes: d.bytes };
      to = .9 * d.bytes / d.total;
      // Files that are already in this browser go by too fast to count.
      if (d.netBytes > 0) { say = `${mb(d.bytes)} of ${mb(d.total)} MB`; const s = (d.total - d.bytes) / rate / 1000; if (rate > 0 && now - d.since > 4000 && s < 3600) rest = s > 90 ? `${Math.round(s / 60)} min left` : `${Math.max(5, Math.ceil(s / 5) * 5)} s left`; }
    } else if (d && d.total > 0) { inAt = inAt || now; to = .9 + .09 * (1 - Math.exp((inAt - now) / 3000)); say = "Starting the game"; } else to = .02;
    shown = Math.max(shown, to); fill.style.width = (shown * 100).toFixed(1) + "%"; bar.setAttribute("aria-valuenow", Math.round(shown * 100)); words.textContent = say; left.textContent = rest;
  }, 250);
})();

// Somebody who followed a friend's link sees that the friend is there. The game itself does the joining.
if (invited || room === "new") {
  const line = document.querySelector("#shell .invite"), say = (t) => { line.textContent = t; line.hidden = false; };
  if (!invited) say("Your race opens when the game starts"); else {
    say("You’re invited to a race");
    const look = () => fetch(`/api/rooms/${room}?v=1`).then(async (r) => {
      if (r.status === 404) { Object.values(window.ueStrings)[0]["Ready: click to play"] = "Click to Play"; if (cover() === "click") at("progress-text").textContent = "Click to Play"; return say("This race has closed"); }
      const n = r.ok ? (await r.json()).players : 0; if (n > 0) say(n === 1 ? "1 person is waiting for you" : `${n} people are waiting for you`);
    }).catch(() => {});
    look(); const again = setInterval(() => { if (/lifted|ended/.test(cover())) clearInterval(again); else if (!document.hidden) look(); }, 20000);
  }
}

// One thing to throw at a time, in a new order each visit.
const food = document.createElement("script"); food.src = "shell/items.js";
food.onload = () => {
  const card = document.querySelector("#shell .food"), img = card.querySelector("img"), [he, en, does] = card.querySelectorAll("figcaption > *"), list = window.food.map((f) => [Math.random(), f]).sort((a, b) => a[0] - b[0]).map((x) => x[1]); let i = 0;
  const next = async () => {
    if (/lifted|ended/.test(cover())) return;
    const [name, hebrew, what, file] = list[i++ % list.length], ready = new Image(); ready.src = `shell/${file}.png`; await ready.decode().catch(() => {});
    card.classList.add("off"); setTimeout(() => { img.src = ready.src; he.textContent = hebrew; en.textContent = name; does.textContent = what; card.hidden = false; requestAnimationFrame(() => card.classList.remove("off")); }, card.hidden ? 0 : 220);
    setTimeout(next, 4500);
  };
  next();
};
document.head.append(food);
}
