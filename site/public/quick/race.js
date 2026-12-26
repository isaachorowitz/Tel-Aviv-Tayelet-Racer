"use strict";
// One fixed tick for phones, keyboards and controllers. Distance is in arcade meters.
const STEP = 1 / 120;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const rides = [
  ["Savta Shosh", "savta", "#08b5aa"],
  ["Shuki", "shuki", "#ed4236"],
  ["Avi Style", "avi", "#995de7"],
  ["Motti Falafel", "motti", "#76ab37"],
  ["Gila Matkot", "gila", "#eb3281"],
  ["Dudu Exit", "dudu", "#94b6c6"],
  ["Noga Waves", "noga", "#ff872e"],
  ["Kobi Express", "kobi", "#93cc29"],
  ["Simcha", "simcha", "#fdf9e6"],
  ["Lime scooter", "kobi", "#abef24"],
  ["E-bike", "noga", "#30c8f2"],
  ["Delivery scooter", "avi", "#ff693d"],
  ["Tuk-tuk", "motti", "#ffbb28"],
  ["Electric wheelchair", "gila", "#be8fff"],
  ["Sherut minibus", "shuki", "#ffd342"],
  ["Golf cart", "savta", "#f5f8e8"],
  // Satire entries have a portrait and no voice. Only vehicle names appear in race alerts.
  ["Eisenkot", "eisenkot", "#1cc9bb", "Coalition Bus"],
  ["Netanyahu", "netanyahu", "#4476dc", "Podium Limo"],
  ["Bennett", "bennett", "#ff8341", "Breakaway Buggy"],
  ["Liberman", "liberman", "#a48aff", "Solo Plow"],
  ["Golan", "golan", "#9cda44", "Ticket Wagon"],
  ["Ben Gvir", "bengvir", "#e74765", "Lost Patrol"],
];
function finishJoke(r) {
  if (!r.done) return "";
  switch (r.ride) {
    case 16: return "Four coalition partners grabbed the wheel. Good thing the bus has four.";
    case 17: return r.place === 2 ? "The victory speech ran longer than the gap to first place." : "";
    case 18: return "All six missing parts just joined Eisenkot’s party.";
    case 19: return "Lane sharing declined. Even the dotted line had to move.";
    case 20: return "The minister handed out speeding tickets. Even the speed cameras got one.";
    case 21: return "Siren on. GPS off. How did we end up at the finish?";
    default: return "";
  }
}
const itemNames = ["Limonana", "Savta's Slipper", "Krembo"];
function sample(arr, progress) {
  const p = clamp(progress, 0, 1) * (arr.length - 1),
    i = Math.floor(p);
  return (arr[i] + ((arr[i + 1] ?? arr[i]) - arr[i]) * (p - i)) / 100;
}
// Survey meters match Festival.h. Scale them once into sprint distance.
function quiet(r, z = r.z) {
  return z >= r.quietStart && z <= r.quietEnd;
}
function flight(r, z = r.z) {
  return clamp((z - r.launch) / r.span, 0, 1);
}
function makeRace(course, ride) {
  const route = courses[course];
  const length = Math.round(1140 + route.meters * 0.22);
  const scale = length / route.meters;
  const launch = route.id === "jerusalem" ? 312 * scale : Infinity;
  const span = 43 * scale;
  const quietStart = route.id === "jerusalem" ? 780 * scale : Infinity;
  const quietEnd = 970 * scale;
  const bots = Array.from({ length: 7 }, (_, i) => ({
    ride: (ride + 1 + i * 2) % rides.length,
    x: i % 2 ? -0.37 : 0.37,
    z: 5 + Math.floor(i / 2) * 5,
    v: 0,
    top: 34.6 + i * 0.94,
    slow: 0,
    i,
  }));
  const drops = [];
  for (let i = 0; i < Math.floor((length - 60) / 58); i++) {
    const lane = [0, 0.56, -0.54, 0.28, -0.57, 0.52, 0, -0.31, 0.42, -0.46][(i + course) % 10];
    const z = 55 + i * 58;
    if ((z >= quietStart && z <= quietEnd) || (z >= launch - 10 && z <= launch + span)) continue;
    drops.push({
      x: lane,
      z: 55 + i * 58,
      kind: i % 4 === 0 ? "box" : i % 4 === 2 ? "zip" : "star",
      used: false,
    });
  }
  return {
    course,
    ride,
    route,
    length,
    launch,
    span,
    quietStart,
    quietEnd,
    air: 0,
    trick: 0,
    held: false,
    clean: true,
    bots,
    drops,
    x: -0.37,
    z: 0,
    v: 0,
    vx: 0,
    time: 0,
    place: 8,
    stars: 0,
    boost: 0,
    shield: 0,
    item: null,
    charge: 0,
    drifts: 0,
    hit: 0,
    done: false,
    steer: 0,
    lit: 0,
    msg: "",
    msgTime: 0,
  };
}
function alertRace(r, msg, note) {
  r.msg = msg;
  r.msgTime = 1.15;
  r.note = note;
}
function boost(r, duration, msg) {
  r.boost = Math.min(3.5, r.boost + duration);
  alertRace(r, msg, 740);
}
function useItem(r) {
  if (r.done || quiet(r) || r.item === null) return;
  if (r.item === 0) boost(r, 2.3, "Limonana!");
  if (r.item === 1) {
    const ahead = r.bots
      .filter((b) => b.z > r.z && b.z < r.length && !quiet(r, b.z))
      .sort((a, b) => b.z - a.z)[0];
    if (ahead) {
      ahead.slow = 2.7;
      const target = rides[ahead.ride];
      alertRace(r, "Savta's Slipper hit " + (target[3] || target[0]), 330);
    } else boost(r, 1.1, "Clear road!");
  }
  if (r.item === 2) {
    r.shield = 5;
    alertRace(r, "Shield up", 625);
  }
  r.item = null;
}
function tick(r, turn, drift) {
  if (r.done) return;
  const dt = STEP;
  for (const k of ["boost", "hit", "shield", "lit", "msgTime"]) r[k] = Math.max(0, r[k] - dt);
  const bend = sample(r.route.bends, r.z / r.length);
  const light = [9, 10, 11, 13].includes(r.ride),
    heavy = [12, 14, 15].includes(r.ride);
  r.steer += (clamp(turn, -1, 1) - r.steer) * dt * 13;
  if (r.air && drift && !r.held && !r.trick && r.air < 0.85) {
    r.trick = r.air;
    r.note = 920;
  }
  r.held = drift;
  const sliding = !r.air && drift && Math.abs(r.steer) > 0.26 && r.v > 17;
  // Only active steering charges a drift. Holding the rail cannot farm boosts.
  if (sliding && Math.abs(r.x) < 0.94) {
    const before = r.charge;
    r.charge = Math.min(2.2, r.charge + dt * (1 + Math.abs(bend)));
    for (const t of [0.36, 0.85, 1.55]) if (before < t && r.charge >= t) r.note = 300 + t * 260;
  } else if (!drift || r.v < 17) {
    if (r.charge >= 0.36) {
      r.drifts++;
      boost(r, r.charge >= 1.55 ? 2.05 : r.charge >= 0.85 ? 1.35 : 0.72, "Drift boost!");
    }
    r.charge = 0;
  }
  const target = (light ? 38.7 : heavy ? 39.6 : 39.2) + (r.boost > 0 ? 16 : 0) - (sliding ? 1.6 : 0);
  r.v += clamp(target - r.v, -dt * 14, dt * (r.boost ? 38 : light ? 18 : heavy ? 13 : 16));
  const traction = light ? 2.05 : heavy ? 1.67 : 1.85;
  r.vx +=
    dt *
    (r.steer * traction * (sliding ? 1.22 : 1) - bend * (r.v / 40) ** 2 * 1.18 - r.vx) *
    (sliding ? 5.1 : 8);
  r.x += r.vx * dt;
  if (Math.abs(r.x) > 1) {
    if (r.air) r.clean = false;
    r.x = Math.sign(r.x);
    r.vx = -r.x * 0.7;
    r.charge = 0;
    if (!r.hit && !r.shield) {
      r.hit = 0.64;
      r.v *= 0.64;
      alertRace(r, "Rail tap", 114);
    }
  }
  const prev = r.z;
  // Stop every racer at the instant the player crosses. A faster kart can
  // pass in the unused fraction of a tick, or bump us after the line.
  r.done = prev + r.v * dt >= r.length;
  const elapsed = r.done ? (r.length - prev) / r.v : dt;
  r.z = r.done ? r.length : prev + r.v * dt;
  r.time += elapsed;
  if (prev < r.launch && r.z >= r.launch) {
    r.charge = 0;
    r.note = 640;
    r.clean = Math.abs(r.x) < 0.96;
  }
  const phase = flight(r);
  if (r.air && phase === 1) {
    if (r.trick && r.clean && Math.abs(r.x) < 0.96) boost(r, 2, "Clean landing!");
    else alertRace(r, "Touchdown", 400);
  }
  r.air = phase > 0 && phase < 1 ? phase : 0;
  if (quiet(r)) {
    r.shield = 0;
    r.msgTime = 0;
  }

  for (const d of r.drops) {
    if (d.used || d.z < prev || d.z > r.z || Math.abs(d.x - r.x) > 0.29) continue;
    d.used = true;
    if (d.kind === "star") {
      r.stars++;
      r.lit = 0.45;
      alertRace(r, "+1 star", 1050);
    }
    if (d.kind === "zip") boost(r, 1.25, "Turbo!");
    if (d.kind === "box") {
      if (r.item !== null) boost(r, 0.8, "Turbo!");
      else {
        r.item = (Math.round((d.z - 55) / 232) + r.course) % 3;
        alertRace(r, itemNames[r.item] + " ready", 510);
      }
    }
  }
  r.place = 1;
  for (const b of r.bots) {
    b.slow = quiet(r, b.z) ? 0 : Math.max(0, b.slow - dt);
    const lane = (b.i % 2 ? -0.39 : 0.39) + 0.31 * Math.sin(b.z * 0.032 + b.i * 2.3);
    b.x += clamp(lane - b.x, -dt * 0.69, dt * 0.69);
    const pace =
      b.top + Math.sin(r.time * 0.8 + b.i) * 1.9 - Math.abs(sample(r.route.bends, b.z / r.length)) * 3;
    b.v += clamp((b.slow > 0 ? pace * 0.38 : pace) - b.v, -dt * 30, dt * (11 + b.i * 0.45));
    b.z += b.v * elapsed;
    if (b.z > r.z) r.place++;
    if (r.done || b.z >= r.length) continue;
    if (quiet(r, b.z)) {
      b.slow = 0;
      continue;
    }
    if (quiet(r) || r.air || (b.z >= r.launch && b.z < r.launch + r.span)) continue;
    if (Math.abs(b.z - r.z) < 2.15 && Math.abs(b.x - r.x) < 0.255 && !r.hit) {
      b.x = clamp(b.x + (b.x > r.x ? 0.28 : -0.28), -0.9, 0.9);
      if (r.shield || r.boost) {
        b.slow = 1.3;
        if (r.msgTime < 0.65) alertRace(r, "Overtake!", 790);
      } else {
        r.v *= 0.88;
        r.vx += b.x > r.x ? -0.7 : 0.7;
        r.note = 135;
      }
      r.hit = 0.36;
    }
  }
}
function reward(r, profile) {
  if (!r.done || r.paid) return;
  r.paid = true;
  const xp = 20 + (8 - r.place) * 5 + r.stars * 3 + Math.min(10, r.drifts);
  const best = profile.best[r.course] || Infinity;
  profile.xp += xp;
  profile.finishes++;
  profile.best[r.course] = Math.min(r.time, best);
  if (r.place === 1) profile.wins++;
  return { xp, record: r.time < best };
}
