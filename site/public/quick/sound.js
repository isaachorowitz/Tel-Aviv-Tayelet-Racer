"use strict";

// The same recordings as the full game, packed locally for offline WebViews.
function raceSound(context) {
  const buffers = new Map(), loops = new Map(), cues = new Set();
  const mix = context.createDynamicsCompressor();
  mix.threshold.value = -10;
  mix.ratio.value = 5;
  mix.connect(context.destination);
  const motors = ["Motor_Idle", "Motor_Low", "Motor_Mid", "Motor_High"];
  const rpm = [2600, 5200, 8400, 11800];
  const beds = {
    boardwalk: "Surf", mixed: "Surf", eilat: "Surf", haifa: "Surf",
    jerusalem: "Alley", deadsea: "DryWind", intercity: "DryWind",
  };
  const script = document.createElement("script");
  script.src = "race-bank.js";
  script.onload = async () => {
    const bank = window.raceBank;
    delete window.raceBank;
    for (const [name, encoded] of Object.entries(bank || {})) {
      try {
        const bytes = Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0));
        buffers.set(name, await context.decodeAudioData(bytes.buffer));
      } catch {
        // Keep the original tone for any cue this device cannot decode.
      }
    }
  };
  document.head.appendChild(script);

  function player(name, repeat) {
    const source = context.createBufferSource(), volume = context.createGain();
    source.buffer = buffers.get(name);
    source.loop = repeat;
    volume.gain.value = 0;
    source.connect(volume).connect(mix);
    source.onended = () => {
      cues.delete(source);
      source.disconnect();
      volume.disconnect();
    };
    return { source, volume };
  }

  function loop(name, gain, rate = 1) {
    if (!buffers.has(name)) return;
    let track = loops.get(name);
    if (!track) {
      if (gain <= 0) return;
      track = player(name, true);
      track.source.start();
      loops.set(name, track);
    }
    track.volume.gain.setTargetAtTime(gain, context.currentTime, .045);
    track.source.playbackRate.setTargetAtTime(rate, context.currentTime, .035);
  }

  function drive(r) {
    const speed = Math.min(1, r.v / 55), presence = quiet(r) ? .18 : 1;
    const revs = Math.min(11800, 2600 + r.v * 160 + (r.air ? 1300 : 0) - Math.abs(r.steer) * 480);
    const ready = motors.every((name) => buffers.has(name));
    if (ready) motors.forEach((name, i) => {
      const from = rpm[i - 1] || 0, to = rpm[i + 1] || 20000;
      const weight = revs < rpm[i] ? (revs - from) / (rpm[i] - from) : (to - revs) / (to - rpm[i]);
      loop(name, Math.sqrt(Math.max(0, weight)) * (.14 + .085 * speed) * (.6 + .4 * presence), revs / rpm[i]);
    });
    loop(beds[r.route.id] || "Boulevard", .21 * presence);
    loop("Music_Balagan", r.time > 0 ? .23 * presence : 0);
    loop("Crowd", (.035 + .15 * Math.max(0, 1 - Math.min(r.z, r.length - r.z) / 85)) * presence);
    loop("Tarmac", r.air ? 0 : speed * (.06 + .1 * Math.abs(r.x)) * presence, .65 + .65 * speed);
    loop("Scrub", !r.air && r.held && Math.abs(r.steer) > .26 && r.v > 17 ? .28 * presence : 0, .85 + speed * .35);
    return ready;
  }

  const sounds = { 114: "Bump", 330: "Slap", 360: "Beep", 390: "Click", 400: "Bump",
    510: "Bell", 625: "Shield", 660: "Click", 720: "Go", 740: "Turbo", 790: "Bell",
    880: "Finish", 920: "Gold", 1050: "Gold" };
  function play(name, gain, rate = 1) {
    if (!buffers.has(name)) return false;
    if (cues.size >= 6) {
      const oldest = cues.values().next().value;
      cues.delete(oldest);
      oldest.stop();
    }
    const { source, volume } = player(name, false);
    volume.gain.value = gain;
    source.playbackRate.value = rate;
    cues.add(source);
    source.start();
    return true;
  }
  function cue(note, race) {
    if (note === 880 && race?.place === 1) {
      const [, id, , satire] = rides[race.ride];
      if (id && !satire) play("V_" + id[0].toUpperCase() + id.slice(1) + "_Win", .72);
    }
    const name = sounds[note] || "Tick";
    return play(name, name === "Turbo" ? .44 : .32, name === "Tick" ? note / 480 : 1);
  }
  function stop() {
    for (const { source } of loops.values()) source.stop();
    for (const source of cues) source.stop();
    loops.clear();
    cues.clear();
  }
  return { drive, cue, stop };
}
