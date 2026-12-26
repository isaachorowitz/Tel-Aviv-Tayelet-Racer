"use strict";
const $ = (id) => document.getElementById(id),
  canvas = document.querySelector("canvas");
const key = "tayelet.quick.v1",
  nativeIOS = window.webkit?.messageHandlers?.quick,
  android = window.QuickAndroid;
const webRoot = "https://tayelet.ziplyne.agency";
const text = (id, value) => {
  if ($(id).textContent !== value) $(id).textContent = value;
};
const format = (s) => {
  const cs = Math.round(s * 100);
  return (
    Math.floor(cs / 6000) +
    ":" +
    String(Math.floor(cs / 100) % 60).padStart(2, "0") +
    "." +
    String(cs % 100).padStart(2, "0")
  );
};
const ordinal = (p) => p + (["", "st", "nd", "rd"][p] || "th");
const countLabel = (n, noun) => n + " " + noun + (n === 1 ? "" : "s");
let profile = { course: 0, ride: 0, xp: 0, wins: 0, finishes: 0, best: {}, audio: true };
let temporary = false;
try {
  const saved = JSON.parse(window.quickSave || android?.load() || localStorage.getItem(key) || "null");
  if (saved && typeof saved === "object") {
    // Recover valid records independently. Bad values must never turn into
    // NaN (or an unbeatable negative time) on the next finish.
    for (const name of ["course", "ride", "xp", "wins", "finishes"]) {
      if (Number.isSafeInteger(saved[name]) && saved[name] >= 0) profile[name] = saved[name];
    }
    profile.wins = Math.min(profile.wins, profile.finishes);
    if (typeof saved.audio === "boolean") profile.audio = saved.audio;
    courses.forEach((_, i) => {
      const time = saved.best?.[i];
      if (Number.isFinite(time) && time > 0) profile.best[i] = time;
    });
  }
} catch {
  temporary = true;
}
function save() {
  try {
    const data = JSON.stringify(profile);
    if (nativeIOS) nativeIOS.postMessage({ type: "save", data });
    else if (android) android.save(data);
    else localStorage.setItem(key, data);
    temporary = false;
  } catch {
    temporary = true;
  }
}
let r,
  mode = "garage",
  startIn = 0,
  held = new Set(),
  touches = new Map(),
  padX = 0,
  padDrift = false,
  driftTap = false,
  buttons = [],
  last = 0,
  accumulator = 0,
  rendered = 0;
let audio, engine, gain, samples;
function enableSound() {
  if (!profile.audio) return;
  try {
    if (!audio) {
      audio = new AudioContext();
      engine = audio.createOscillator();
      gain = audio.createGain();
      gain.gain.value = 0;
      engine.type = "triangle";
      engine.connect(gain).connect(audio.destination);
      engine.start();
      samples = raceSound(audio);
    }
    if (audio.state === "suspended" || audio.state === "interrupted") audio.resume().catch(() => {});
  } catch {}
}
function tone(frequency, duration = 0.12) {
  if (!audio || !profile.audio || (mode === "garage" && audio.state !== "running")) return;
  if (samples?.cue(frequency, r)) return;
  const osc = audio.createOscillator(),
    vol = audio.createGain(),
    at = audio.currentTime;
  osc.frequency.value = frequency;
  osc.type = "triangle";
  vol.gain.value = 0.13;
  vol.gain.exponentialRampToValueAtTime(0.001, at + duration);
  osc.connect(vol).connect(audio.destination);
  osc.start();
  osc.stop(at + duration);
}
function clearInput() {
  held.clear();
  touches.clear();
  padX = 0;
  padDrift = false;
  driftTap = false;
  for (const el of document.querySelectorAll(".down")) el.classList.remove("down");
  if (gain) gain.gain.value = 0;
  samples?.stop();
}
function setMode(value) {
  mode = value;
  rendered = -Infinity;
  clearInput();
  last = 0;
  accumulator = 0;
  $("garage").hidden = !["garage", "picker", "help"].includes(mode);
  $("hud").hidden = !["race", "paused"].includes(mode);
  $("cover").hidden = ["race", "garage"].includes(mode);
  $("garage").inert = $("hud").inert = !$("cover").hidden;
}
function level() {
  return Math.floor(profile.xp / 100);
}
function garage() {
  setMode("garage");
  r = makeRace(profile.course, profile.ride);
  text("city", r.route.title);
  const [name, portrait, , vehicle] = rides[r.ride];
  text("rider", vehicle ? name + " · Satire" : name);
  $("ride").setAttribute("aria-label", "Choose ride, " + (vehicle ? name + ", " + vehicle + ", satire" : name));
  $("portrait").hidden = !portrait;
  if (portrait) $("portrait").src = "racers/" + portrait + ".webp";
  else $("portrait").removeAttribute("src");
  text("profile", "Guest · Lv " + (level() + 1));
  text("best", profile.best[r.course] ? "Best " + format(profile.best[r.course]) : "No time yet");
  text("wins", temporary ? "Session only" : countLabel(profile.wins, "win") + " · " + profile.xp + " XP");
  text("audio", profile.audio ? "Sound On" : "Sound Off");
  $("audio").setAttribute("aria-pressed", String(profile.audio));
}
function select(key, index) {
  profile[key] = index;
  save();
  garage();
  tone(390);
}
function change(key, step) {
  const count = key === "course" ? courses.length : rides.length;
  select(key, (profile[key] + count + step) % count);
}
function dialog(state, title, primary, action, secondary, back) {
  setMode(state);
  text("title", title);
  $("sheet").replaceChildren();
  $("sheet").scrollTop = 0;
  text("primary", primary);
  $("primary").onclick = action;
  $("secondary").hidden = !secondary;
  text("secondary", secondary || "");
  $("secondary").onclick = back || null;
  $("primary").focus({ preventScroll: true });
}
function add(tag, value) {
  const el = document.createElement(tag);
  el.textContent = value;
  $("sheet").append(el);
  return el;
}
function picker(key) {
  const isCity = key === "course";
  dialog("picker", isCity ? "Course" : "Ride", "Cancel", garage);
  const labels = isCity ? courses.map((c) => c.title) : rides.map(([name, , , vehicle]) =>
    vehicle ? name + " · " + vehicle : name);
  labels.forEach((label, i) => {
    const b = add("button", label);
    if (!isCity) {
      const face = document.createElement("img");
      face.alt = "";
      face.src = "racers/" + rides[i][1] + ".webp";
      b.className = "rider-choice";
      b.append(face);
    }
    b.onclick = () => select(key, i);
    b.setAttribute("aria-pressed", String(i === profile[key]));
  });
  $("sheet").querySelector("[aria-pressed=true]").focus();
}
$("city").onclick = () => picker("course");
$("ride").onclick = () => picker("ride");
$("nextCity").onclick = () => change("course", 1);
$("prevCity").onclick = () => change("course", -1);
$("nextRide").onclick = () => change("ride", 1);
$("prevRide").onclick = () => change("ride", -1);
$("audio").onclick = () => {
  profile.audio = !profile.audio;
  save();
  enableSound();
  garage();
  tone(660);
};
$("help").onclick = () => {
  dialog("help", "How to Race", "Got It", garage);
  add("p", "Your ride accelerates automatically. Steer with the arrows, A and D, or the left stick.");
  add("p", "Hold Drift, Space or controller A as you turn. Release when sparks fly for a boost.");
  add(
    "p",
    "Collect a box, then press its name, E or controller X. Limonana boosts speed, Savta's Slipper hits the leader and Krembo shields you.",
  );
  add("p", "Tap Drift in midair over Jerusalem’s rooftops. Land clear of the rails for a boost.");
  add("p", "Stars earn XP. Every 100 XP adds a level. Gold kart trim unlocks at levels 2 and 3.");
  add("p", temporary ? "Records last for this session." : "Demo records stay on this device.");
};
function start() {
  enableSound();
  r = makeRace(profile.course, profile.ride);
  setMode("race");
  startIn = 2.4;
  tone(360);
  hud();
}
$("start").onclick = start;
$("computer").onclick = () => toComputer($("computer").querySelector("span"));
function pause() {
  if (mode !== "race") return;
  dialog(
    "paused",
    "Paused",
    "Resume",
    () => {
      enableSound();
      setMode("race");
    },
    "Garage",
    garage,
  );
  add("p", r.route.title + " · " + format(r.time));
  add("button", "Restart Race").onclick = start;
  if (audio) audio.suspend().catch(() => {});
}
$("pause").onclick = pause;
window.quickBack = () => {
  if (mode === "garage") return false;
  if (mode === "race") pause();
  else if (mode === "paused") $("primary").click();
  else garage();
  return true;
};
function applyLink(query) {
  const p = new URLSearchParams(query);
  for (const [name, count] of [
    ["course", courses.length],
    ["ride", rides.length],
  ]) {
    const value = p.get(name) ?? (name === "ride" ? p.get("racer") : null);
    if (value !== null && /^\d{1,2}$/.test(value) && Number(value) < count) profile[name] = Number(value);
    if (!Number.isInteger(profile[name]) || profile[name] < 0 || profile[name] >= count) profile[name] = 0;
  }
  garage();
}
window.quickLink = (query) => {
  if (mode === "race" || mode === "paused") {
    pause();
    dialog(
      "paused",
      "Open Shared Race?",
      "Keep Racing",
      () => {
        enableSound();
        setMode("race");
      },
      "Leave Race",
      () => applyLink(query),
    );
  } else applyLink(query);
};
async function share() {
  await sendOut(
    $("share"),
    "I finished " +
      ordinal(r.place) +
      " in " +
      format(r.time) +
      " on " +
      r.route.title +
      " in the Tayelet Racer phone demo. Beat my time!",
    webRoot + "/quick/?course=" + r.course + "&ride=" + r.ride,
  );
}
const toComputer = (button) => sendOut(button, "Play the full Tayelet Racer on a computer.", webRoot + "/");
async function sendOut(button, message, url) {
  try {
    if (nativeIOS) {
      nativeIOS.postMessage({ type: "share", data: message + " " + url });
      return;
    }
    if (android) {
      android.share(message + " " + url);
      return;
    }
    if (navigator.share) {
      await navigator.share({ text: message, url });
      return;
    }
  } catch (e) {
    if (e.name === "AbortError") return;
  }
  try {
    await navigator.clipboard.writeText(message + " " + url);
    const label = button.textContent;
    if (label === "Link Copied") return;
    button.textContent = "Link Copied";
    setTimeout(() => { button.textContent = label; }, 2000);
  } catch {
    if (!button.isConnected || !["garage", "finish"].includes(mode)) return;
    if (mode === "garage") dialog("help", "Copy Game Link", "Done", garage);
    let field = $("sheet").querySelector("input");
    if (!field) field = add("input", "");
    field.readOnly = true;
    field.value = url;
    field.setAttribute("aria-label", "Game link");
    field.focus();
    field.select();
  }
}
function finish() {
  const result = reward(r, profile);
  save();
  dialog("finish", ordinal(r.place) + " Place · " + format(r.time), "Race Again", start, "Garage", garage);
  tone(880, 0.42);
  add("p", r.route.title + " · " + rides[r.ride][0]);
  const joke = finishJoke(r);
  if (joke) add("p", joke);
  add("b", (result.record ? "Personal best · " : "") + "+" + result.xp + " XP");
  add("p", countLabel(r.stars, "star") + " · " + countLabel(r.drifts, "drift") + " · Level " + (level() + 1));
  if (temporary) add("p", "Storage unavailable. Progress lasts for this session.");
  add("p", "Phone demo · Play the full game on a computer.");
  const computer = add("button", "Send to My Computer");
  computer.onclick = () => toComputer(computer);
  const shareButton = add("button", "Share Race");
  shareButton.id = "share";
  shareButton.onclick = share;
}
function item() {
  if (mode === "race" && startIn <= 0) useItem(r);
}
$("item").onclick = item;
function touch(pointer, id) {
  const before = touches.get(pointer);
  if (before === id) return;
  if (id) touches.set(pointer, id);
  else touches.delete(pointer);
  if (before && ![...touches.values()].includes(before)) $(before).classList.remove("down");
  if (id) $(id).classList.add("down");
}
for (const id of ["left", "right", "drift"]) {
  const el = $(id);
  el.onpointerdown = (e) => {
    if (mode !== "race" || e.button !== 0) return;
    e.preventDefault();
    el.setPointerCapture(e.pointerId);
    touch(e.pointerId, id);
    if (id === "drift" && r.air) driftTap = true;
  };
  el.onpointermove = (e) => {
    if (id === "drift" || !touches.has(e.pointerId)) return;
    const target = document.elementFromPoint(e.clientX, e.clientY)?.id;
    if (target === "left" || target === "right") touch(e.pointerId, target);
  };
  el.onlostpointercapture =
    el.onpointercancel =
    el.onpointerup =
      (e) => touch(e.pointerId, null);
  el.oncontextmenu = (e) => e.preventDefault();
}
document.addEventListener("keydown", (e) => {
  if (e.altKey || e.metaKey || e.ctrlKey) return;
  // A held drift key must not activate a newly focused dialog button.
  if (e.repeat && (e.code === "Space" || e.code === "Enter")) {
    e.preventDefault();
    return;
  }
  if (e.code === "Escape") {
    if (!e.repeat) window.quickBack();
    return;
  }
  if (mode === "garage" && e.code === "Enter" && document.activeElement === document.body) {
    start();
    return;
  }
  if (mode === "paused" && e.code === "KeyP" && !e.repeat) {
    $("primary").click();
    return;
  }
  if (mode !== "race") return;
  if (["Space", "ArrowLeft", "ArrowRight", "KeyA", "KeyD", "KeyE", "KeyP", "ShiftLeft"].includes(e.code)) {
    e.preventDefault();
    held.add(e.code);
    if (e.repeat) return;
    if (r.air && (e.code === "Space" || e.code === "ShiftLeft")) driftTap = true;
    if (e.code === "KeyE") item();
    if (e.code === "KeyP") pause();
  }
});
document.addEventListener("keyup", (e) => held.delete(e.code));
function background() {
  nativePad = null;
  waitForNeutral = !nativeIOS && !android;
  if (mode === "race") pause();
  else {
    clearInput();
    if (audio) audio.suspend().catch(() => {});
  }
}
window.quickPause = background;
window.addEventListener("blur", background);
window.addEventListener("pagehide", background);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) background();
});
// Native controllers supply the same standard button indices as Web Gamepad.
let nativePad = null, waitForNeutral = false;
window.quickPad = (axis, mask) => {
  if (document.hidden) return;
  nativePad =
    mask < 0
      ? null
      : { axes: [axis], buttons: Array.from({ length: 16 }, (_, i) => ({ pressed: !!(mask & (1 << i)) })) };
  // Native hosts report changes, so a quick press and release can both
  // arrive before the next animation frame.
  if (nativePad) poll();
  else buttons = [];
};
function poll() {
  let pad;
  try {
    pad = nativePad || Array.from(navigator.getGamepads?.() || []).find(Boolean);
  } catch {}
  if (!pad) {
    padX = 0;
    padDrift = false;
    buttons = [];
    waitForNeutral = false;
    return;
  }
  const now = pad.buttons.map((b) => b.pressed),
    press = (i) => now[i] && !buttons[i];
  if (waitForNeutral) {
    waitForNeutral = now.some(Boolean) || Math.abs(pad.axes[0] || 0) >= 0.12;
    buttons = now;
    return;
  }
  if (mode === "garage") {
    if (press(14) || press(15)) change("course", press(15) ? 1 : -1);
    if (press(12) || press(13)) change("ride", press(13) ? 1 : -1);
    if (press(0) || press(9)) start();
  } else if (mode === "race") {
    const axis = pad.axes[0] || 0;
    padX = now[14] ? -1 : now[15] ? 1 : Math.abs(axis) < 0.12 ? 0 : axis;
    padDrift = !!(now[0] || now[5]);
    if (r.air && (press(0) || press(5))) driftTap = true;
    if (press(2)) item();
    if (press(9)) pause();
  } else if (press(1)) window.quickBack();
  else if (press(9)) $("primary").click();
  else if (press(12) || press(13) || press(0)) {
    const choices = [...$("cover").querySelectorAll("button:not([hidden])")];
    const current = choices.indexOf(document.activeElement);
    if (press(0)) (choices[current] || $("primary")).click();
    else {
      const step = press(13) ? 1 : -1;
      choices[(Math.max(0, current) + step + choices.length) % choices.length].focus();
    }
  }
  buttons = now;
}
function hud() {
  text("position", ordinal(r.place) + " / 8");
  text("clock", format(r.time));
  $("route").value = r.z / r.length;
  let place = r.route.title;
  for (const [at, name] of r.route.places) if (at <= r.z / r.length) place = name;
  text("place", place);
  text("speed", Math.round(r.v * 3.6) + " km/h");
  text("stars", "★ " + r.stars);
  text(
    "toast",
    startIn > 0
      ? String(Math.ceil(startIn / 0.8))
      : r.time < 0.75
        ? "GO!"
        : r.msgTime > 0
          ? r.msg
          : r.charge >= 0.36
            ? "Release Drift"
            : r.shield
              ? "Shield"
              : r.boost
                ? "Turbo"
                : "",
  );
  if (quiet(r)) text("toast", "Kotel · Items off");
  else if (r.air) text("toast", r.trick ? "Air trick!" : "Tap Drift for a trick");
  else if (r.launch - r.z > 0 && r.launch - r.z < 60) text("toast", "Rooftop jump ahead");
  text("item", quiet(r) ? "Off" : r.item === null ? "Item" : itemNames[r.item]);
  $("item").disabled = quiet(r) || r.item === null;
}
function resize() {
  if (!innerWidth || !innerHeight) return;
  const scale = Math.min(devicePixelRatio || 1, 2, Math.sqrt(2200000 / (innerWidth * innerHeight)));
  canvas.width = Math.round(innerWidth * scale);
  canvas.height = Math.round(innerHeight * scale);
  rendered = -Infinity;
}
window.addEventListener("resize", resize);
const motion = window.matchMedia?.("(prefers-reduced-motion: reduce)");
motion?.addEventListener?.("change", () => { rendered = -Infinity; });
function frame(now) {
  requestAnimationFrame(frame);
  if (document.hidden) return;
  poll();
  let delta = last ? Math.min(0.1, (now - last) / 1000) : 0;
  last = now;
  if (mode === "race") {
    const pointers = [...touches.values()];
    const direction =
      Number(held.has("ArrowRight") || held.has("KeyD") || pointers.includes("right")) -
      Number(held.has("ArrowLeft") || held.has("KeyA") || pointers.includes("left"));
    const drifting = held.has("Space") || held.has("ShiftLeft") || pointers.includes("drift") || padDrift;
    if (startIn > 0) {
      const from = Math.ceil(startIn / 0.8);
      const countdown = Math.min(startIn, delta);
      startIn -= countdown;
      delta -= countdown;
      if (Math.ceil(startIn / 0.8) !== from) tone(startIn ? 360 : 720);
    }
    if (startIn <= 0) {
      accumulator += delta;
      while (accumulator >= STEP && !r.done) {
        tick(r, direction || padX, drifting || driftTap);
        driftTap = false;
        accumulator -= STEP;
      }
      if (r.note) {
        tone(r.note);
        r.note = 0;
      }
      if (r.done) finish();
    }
    if (mode === "race" && gain && profile.audio) {
      gain.gain.value = samples?.drive(r) || startIn > 0 ? 0 : 0.034;
      engine.frequency.value = 49 + r.v * 2.45;
    }
    hud();
  }
  const preview = ["garage", "picker", "help"].includes(mode);
  const reduce = !!motion?.matches;
  if (mode !== "race" && rendered !== -Infinity && (mode !== "garage" || reduce || now - rendered < 50)) return;
  const previewTime = reduce ? 0 : now / 1000;
  draw(canvas, r, preview ? previewTime : r.time, preview, level(), reduce);
  rendered = now;
}
resize();
applyLink(window.quickQuery || location.search);
requestAnimationFrame(frame);
