// The computer's first page. Phones get their own from the server.
// On an invitation the link to send is the invitation itself.
const room = document.documentElement.dataset.room, link = `https://tayelet.ziplyne.agency/${room ? `r/${room}` : ""}`;
// The isolated game page checks the adapter, texture formats, memory and threading.
const canStart = !!navigator.gpu?.requestAdapter && typeof WebAssembly === "object";
if (!canStart) {
  for (const friends of document.querySelectorAll(".friends")) friends.remove();
  for (const play of document.querySelectorAll(".way.play")) {
    const reason = document.createElement("li"), copy = play.querySelector(".go");
    reason.className = "unsupported";
    reason.textContent = "This browser can’t run the game. Open the link in Chrome or Edge.";
    play.querySelector(".needs").replaceChildren(reason);
    copy.href = room ? `/r/${room}` : "/";
    copy.textContent = "Copy Link";
    copy.addEventListener("click", async (e) => {
      e.preventDefault();
      try { await navigator.clipboard.writeText(link); copy.textContent = "Link Copied"; } catch {
        const text = document.createElement("p"); text.className = "link"; text.textContent = link; copy.replaceWith(text);
      }
    });
  }
}

// On a French keyboard the keys in those places have other letters.
navigator.keyboard?.getLayoutMap?.().then((keys) => {
  if (keys.get("KeyW") !== "z") return;
  for (const [i, key] of [...document.querySelectorAll(".keys kbd")].entries()) key.textContent = "ZQSD"[i];
}).catch(() => {});
