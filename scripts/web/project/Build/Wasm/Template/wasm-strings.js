// The loading screen's words and looks. The page runs this file before its first check, so a browser that cannot play sees the same screen.
// The same English for every language: the game itself is in English. build.sh puts the picture and the type into shell/.
window.ueStrings = window.ueStrings || {};
window.ueStrings[(navigator.language || "en").toLowerCase().split("-")[0]] = {
  "Ready: click to play": "Click to Play", "Ready: preparing shaders...": "Almost ready...", "Starting...": "Loading...", "Get the downloadable version": "Download for Mac",
};
const look = document.createElement("link"); look.rel = "stylesheet"; look.href = "shell/cover.css"; document.head.append(look);
document.getElementById("shell").innerHTML = '<div class="name"><p><span>Tel Aviv</span><span lang="he" dir="rtl">טיילת תל אביב</span></p><b>Tayelet Racer</b><svg viewBox="0 0 340 22" preserveAspectRatio="none" aria-hidden="true"><path stroke="#ff5b38" d="M0 5q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/><path stroke="#ffc93c" d="M0 11q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/><path stroke="#25c2b5" d="M0 17q17-7 34 0t34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0 34 0"/></svg></div>';
