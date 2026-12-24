// On an invitation the link to send is the invitation itself.
const room = document.documentElement.dataset.room, link = `https://tayelet.ziplyne.agency/${room ? `r/${room}` : ""}`, who = navigator.userAgent;
const phone = /iPhone|iPad|Android/.test(who) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
function send(go, words) {
  go.href = room ? `/r/${room}` : "/";
  go.textContent = words;
  go.addEventListener("click", async (e) => {
    e.preventDefault();
    if (phone && navigator.share) return navigator.share({ title: document.title, url: link }).catch(() => {});
    // Without permission to copy, the address itself goes on the button's place, ready to hold and copy.
    try { await navigator.clipboard.writeText(link); go.textContent = "Link Copied"; } catch {
      const text = document.createElement("p"); text.className = "link"; text.textContent = link.slice(8).replace(/\/$/, ""); go.replaceWith(text);
    }
  });
}
// The game needs a computer, so on a phone or tablet the button sends the link instead.
if (phone) {
  for (const other of document.querySelectorAll(".mac, .friends")) other.remove();
  for (const needs of document.querySelectorAll(".needs")) needs.innerHTML = room ? "<li>Free</li><li>400 MB</li>" : "<li>Free</li><li>On a computer, in Chrome or Edge</li>";
  for (const title of document.querySelectorAll(".way h2")) title.remove();
  for (const go of document.querySelectorAll(".go")) send(go, navigator.share ? "Send to My Computer" : "Copy Link");
  // The game cannot run here, but its film can. Nothing of it is fetched before the tap.
  const watch = document.getElementById("watch");
  watch.hidden = false;
  watch.querySelector(".clip").addEventListener("click", (e) => {
    const film = Object.assign(document.createElement("video"), { src: "https://tayelet-files.ziplyne.agency/film/1.1.mp4", poster: "/film.webp", muted: true, playsInline: true, controls: true, autoplay: true });
    e.currentTarget.replaceWith(film);
    film.focus();
    film.play().catch(() => {});
  }, { once: true });
} else if (/Safari\//.test(who) && !/Chrome|Chromium|Edg|OPR/.test(who)) {
  // Safari can freeze on a game this size, so there the Mac game comes first and the link is for Chrome.
  for (const other of document.querySelectorAll(".friends")) other.remove();
  for (const ways of document.querySelectorAll(".ways")) {
    const play = ways.querySelector(".play .go"), mac = ways.querySelector(".mac .go");
    if (mac) { mac.classList.remove("plain"); play.classList.add("plain"); ways.prepend(mac.parentElement); }
    send(play, "Copy Link");
  }
}

// On a French keyboard the keys in those places have other letters.
navigator.keyboard?.getLayoutMap?.().then((keys) => {
  if (keys.get("KeyW") !== "z") return;
  for (const [i, key] of [...document.querySelectorAll(".keys kbd")].entries()) key.textContent = "ZQSD"[i];
}).catch(() => {});

// A lone player sees no count, as in the game.
const pill = document.getElementById("now");
async function count() {
  if (document.hidden) return;
  const n = await fetch("/api/now").then((r) => (r.ok ? r.json() : { now: 0 })).then((j) => j.now, () => 0);
  pill.hidden = !(n > 1);
  if (n > 1) pill.lastElementChild.textContent = `${n.toLocaleString("en-US")} Playing Now`;
}
count();
setInterval(count, 60000);
document.addEventListener("visibilitychange", count);
