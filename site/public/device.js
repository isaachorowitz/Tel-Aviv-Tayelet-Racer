// The server tells phones from computers by name. An iPad, and a phone asking for desktop sites, name a computer: their touch screen gives them away.
(() => {
  const named = navigator.userAgentData?.mobile || /iPhone|iPad|iPod|Android|Mobile/.test(navigator.userAgent);
  const touch = !/Windows|CrOS/.test(navigator.userAgent) && ((/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1) ||
    (matchMedia("(pointer: coarse)").matches && !matchMedia("(any-pointer: fine)").matches));
  if (named || touch) document.documentElement.dataset.phone = "";
  if (named || !touch) return;
  const remembered = () => /(?:^|;\s*)device=phone(?:;|$)/.test(document.cookie);
  try {
    if (remembered()) return;
    document.cookie = "device=phone; Path=/; Max-Age=31536000; SameSite=Lax; Secure";
    if (remembered()) location.reload();
  } catch { /* Some private browsers block cookie access. */ }
})();
