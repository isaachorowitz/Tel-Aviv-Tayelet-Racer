// On an invitation the link to send is the invitation itself.
const room = document.documentElement.dataset.room, link = `https://tayelet.ziplyne.agency/${room ? `r/${room}` : ""}`;
const touch = matchMedia("(pointer: coarse)").matches || (navigator.maxTouchPoints > 0 && !matchMedia("(any-pointer: fine)").matches);
// The isolated game page checks the adapter, texture formats, memory and threading.
const canStart = !!navigator.gpu?.requestAdapter && typeof WebAssembly === "object";
function send(go) {
  go.href = room ? `/r/${room}` : "/";
  go.textContent = touch && navigator.share ? "Send to My Computer" : "Copy Link";
  go.addEventListener("click", async (e) => {
    e.preventDefault();
    if (touch && navigator.share) {
      try { await navigator.share({ title: document.title, url: link }); return; }
      catch (error) { if (error.name === "AbortError") return; }
    }
    try { await navigator.clipboard.writeText(link); go.textContent = "Link Copied"; } catch {
      const text = document.createElement("p"); text.className = "link"; text.textContent = link; go.replaceWith(text);
    }
  });
}
if (touch) {
  for (const mac of document.querySelectorAll(".mac")) mac.remove();
  const watch = document.getElementById("watch");
  watch.hidden = false;
  watch.querySelector(".clip").addEventListener("click", (e) => {
    const film = Object.assign(document.createElement("video"), { src: "https://tayelet-files.ziplyne.agency/film/1.1.mp4", poster: "/film.webp", muted: true, playsInline: true, controls: true, autoplay: true });
    e.currentTarget.replaceWith(film);
    film.focus();
    film.play().catch(() => {});
  }, { once: true });
}
if (!canStart) for (const friends of document.querySelectorAll(".friends")) friends.remove();
for (const play of document.querySelectorAll(".way.play")) {
  const needs = play.querySelector(".needs");
  if (!canStart) {
    const reason = document.createElement("li");
    reason.className = "unsupported";
    reason.textContent = "Open the full game on a computer with WebGPU.";
    needs.replaceChildren(reason);
    const share = play.querySelector(".go");
    send(share);
    if (!room) {
      const quick = document.createElement("a");
      quick.href = "/quick/";
      quick.className = "go";
      quick.textContent = "Quick Race";
      share.before(quick);
      share.classList.add("plain");
      document.querySelector('.shortcuts a[href="/quick/"]')?.remove();
    }
  } else {
    needs.innerHTML = "<li>Free</li><li>400 MB</li><li>" + (touch ? "Touch controls" : "WebGPU") + "</li>";
    if (touch) {
      const share = document.createElement("a");
      share.className = "go plain share";
      send(share);
      needs.before(share);
    }
  }
}

// On a French keyboard the keys in those places have other letters.
navigator.keyboard?.getLayoutMap?.().then((keys) => {
  if (keys.get("KeyW") !== "z") return;
  for (const [i, key] of [...document.querySelectorAll(".keys kbd")].entries()) key.textContent = "ZQSD"[i];
}).catch(() => {});
