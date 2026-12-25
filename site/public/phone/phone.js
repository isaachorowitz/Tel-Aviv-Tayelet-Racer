// The link to open on the computer is the one the phone was given: an invitation, a challenge or the first page.
const room = document.documentElement.dataset.room;
const link = "https://tayelet.ziplyne.agency" + (room ? `/r/${room}` : location.pathname.startsWith("/play") ? "/play/" + location.search : "/");
const send = document.getElementById("send");
send.addEventListener("click", async () => {
  if (navigator.share) {
    try { await navigator.share({ title: document.title, url: link }); return; }
    catch (error) { if (error.name === "AbortError") return; }
  }
  try { await navigator.clipboard.writeText(link); send.textContent = "Link Copied"; }
  catch { document.querySelector(".address").textContent = link.replace("https://", ""); send.remove(); }
});
document.querySelector(".clip").addEventListener("click", (e) => {
  const film = Object.assign(document.createElement("video"), { src: "https://tayelet-files.ziplyne.agency/film/1.1.mp4", poster: "/film.webp", muted: true, playsInline: true, controls: true, autoplay: true });
  e.currentTarget.replaceWith(film);
  film.focus();
  film.play().catch(() => {});
}, { once: true });
