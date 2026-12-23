const link = "https://tayelet.ziplyne.agency/", who = navigator.userAgent;
const phone = /iPhone|iPad|Android/.test(who) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
function send(go, words) {
  go.href = "/";
  go.textContent = words;
  go.addEventListener("click", async (e) => {
    e.preventDefault();
    if (phone && navigator.share) return navigator.share({ title: document.title, url: link }).catch(() => {});
    // Without permission to copy, the address itself goes on the button's place, ready to hold and copy.
    try { await navigator.clipboard.writeText(link); go.textContent = "Link Copied"; } catch {
      const text = document.createElement("p"); text.className = "link"; text.textContent = link.slice(8, -1); go.replaceWith(text);
    }
  });
}
// The game needs a computer, so on a phone or tablet the button sends the link instead.
if (phone) {
  for (const mac of document.querySelectorAll(".mac")) mac.remove();
  for (const needs of document.querySelectorAll(".needs")) needs.innerHTML = "<li>Free to play on a computer, in Chrome or Edge</li>";
  for (const go of document.querySelectorAll(".go")) send(go, navigator.share ? "Send to My Computer" : "Copy Link");
} else if (/Safari\//.test(who) && !/Chrome|Chromium|Edg|OPR/.test(who)) {
  // Safari can freeze on a game this size, so there the Mac game comes first and the link is for Chrome.
  for (const ways of document.querySelectorAll(".ways")) {
    const [play, mac] = ways.querySelectorAll(".go");
    mac.classList.remove("plain"); play.classList.add("plain"); ways.prepend(mac.parentElement); send(play, "Copy Link for Chrome");
  }
}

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
