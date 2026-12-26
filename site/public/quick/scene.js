"use strict";
// Same six survey stations as RaceSeries.h, measured in Quick Race meters.
function roadside(r, objects) {
  const oldCity = r.route.id === "jerusalem";
  const shopsEnd = (266 * r.length) / r.route.meters;
  if (oldCity && (r.z <= shopsEnd || quiet(r))) return;
  for (let slot = 0; slot < 6; slot++) {
    const station = r.length * (0.1 + slot * 0.158);
    const distance = station - r.z;
    if (distance <= 8 || distance >= 94 || (oldCity && (station <= shopsEnd || quiet(r, station)))) continue;
    // Mount on the outside of the approaching bend. Pick once by station,
    // independent of steering or camera position, so it never swaps sides.
    const turn = sample(r.route.bends, (station - 30) / r.length) +
      sample(r.route.bends, (station - 15) / r.length);
    const side = Math.abs(turn) < 0.1 ? (slot % 2 ? -1 : 1) : -Math.sign(turn);
    objects.push({ z: station, x: 0, side, baba: slot === 0 || slot === 3 || slot === 4 });
  }
}

function projectBoard(board, x, y, w, distance) {
  const side = board.side;
  const shoulder = side * (x - W / 2) + w * 1.09;
  const edge = W / 2 + side * Math.max(W * 0.055, shoulder);
  const room = (side > 0 ? W - edge : edge) - W * 0.012;
  const width = Math.min(room, W * 0.39, H * 0.5, (y - H * 0.19) * 480 / 220, (W * 20) / (distance + 16));
  if (width < W * 0.14 || shoulder < -W * 0.13) return;
  const scale = width / 480;
  const left = edge - (side < 0 ? width : 0);
  local(left, y - 220 * scale, scale);
  ctx.globalAlpha = Math.min(1, (94 - distance) / 16, (distance - 8) / 8,
    (shoulder / W + 0.13) / 0.065, (width / W - 0.14) / 0.035);
  // One cantilevered signpost planted in the verge, even beside open water.
  // At long range the artwork is wider than a scaled road prop. Allow
  // for the full concrete footing before placing its center on the verge.
  const post = x + side * (w * 1.09 + Math.max(w * 0.16, 22 * scale));
  const pole = (post - left) / scale;
  rect(pole - 11, 179, 22, 41, "#233942");
  rect(pole - 7, 179, 6, 41, "#98abb0");
  rect(pole - 20, 213, 40, 7, "#233942");
  line("#233942", 11, pole, 185, 240, 185);
  billboard(board.baba);
  ctx.restore();
}

function billboard(baba) {
  const paper = "#fff5df", orange = "#eb521c", coffee = "#32190f";
  rect(0, 0, 480, 184, "#152933");
  rect(5, 5, 470, 170, baba ? paper : "#f4f0e4");
  if (!baba) return;
  rect(5, 5, 127, 170, orange);
  rect(132, 123, 343, 52, coffee);
  // Speech bubble B, with the smile cut into the lower counter.
  ctx.fillStyle = paper;
  ctx.beginPath();
  ctx.moveTo(35, 115);
  ctx.lineTo(35, 41);
  ctx.bezierCurveTo(35, 5, 106, 10, 85, 53);
  ctx.bezierCurveTo(114, 67, 104, 110, 75, 110);
  ctx.lineTo(51, 110);
  ctx.lineTo(39, 118);
  ctx.quadraticCurveTo(35, 120, 35, 115);
  ctx.fill();
  ctx.fillStyle = orange;
  ctx.beginPath();
  ctx.moveTo(50, 49);
  ctx.lineTo(50, 41);
  ctx.bezierCurveTo(50, 26, 75, 26, 75, 41);
  ctx.lineTo(75, 49);
  ctx.closePath();
  ctx.moveTo(47, 98);
  ctx.lineTo(47, 79);
  ctx.bezierCurveTo(47, 55, 87, 55, 87, 79);
  ctx.quadraticCurveTo(87, 98, 68, 98);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = paper;
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(55, 79);
  ctx.quadraticCurveTo(67, 91, 79, 79);
  ctx.stroke();
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  function copy(text, x, y, px, max, color) {
    ctx.font = "bold " + px + "px Rubik, sans-serif";
    ctx.fillStyle = color;
    ctx.fillText(text, x, y, max);
  }
  copy("baba", 68, 143, 43, 113, paper);
  copy("Translate and", 303, 38, 45, 319, coffee);
  copy("speak Hebrew", 303, 89, 47, 319, coffee);
  copy("Download at itsbaba.com", 303, 149, 29, 322, paper);
}

// Projection storage belongs to the single canvas, not to any saved race.
const roadRows = Array.from({ length: 141 }, () => ({}));
function draw(canvas, r, t, garage, level, reduce = false) {
  const moving = !quiet(r) && !reduce;
  ctx = canvas.getContext("2d", { alpha: false });
  W = canvas.width;
  H = canvas.height;
  const portrait = H > W * 1.08;
  horizon = Math.round(H * (garage && portrait ? 0.165 : 0.32));
  skyline(r.course);
  ctx.drawImage(sky, 0, 0);
  const pos = garage ? (18 + t * 3) % r.length : r.z;
  const ground = garage && portrait ? H * 0.374 : H * (portrait ? 0.724 : 0.802);
  const base = Math.min(W * (portrait ? 0.61 : 0.46), H * 0.72);
  const offset = garage ? (portrait ? 0 : W * 0.213) : 0;
  const side = garage ? 0 : r.x;
  const perspective = r.boost > 0 ? 8.2 : 9;
  // Integrate heading ahead of the camera into projected strips. Sample survey
  // width and grade independently; the player's lane stays fixed in view.
  const rows = roadRows;
  let curve = 0,
    dx = 0;
  const slope = sample(r.route.hills, pos / r.length);
  for (let i = -7; i <= 133; i++) {
    const z = Math.floor(pos) + i,
      d = z - pos,
      q = perspective / (d + perspective);
    const bend = sample(r.route.bends, z / r.length);
    if (i > 0) {
      dx += bend * 0.0071;
      curve += dx;
    }
    const hill = sample(r.route.hills, z / r.length) - slope;
    const y = horizon + (ground - horizon) * q - H * 0.065 * hill * (1 - q);
    const w = base * q * sample(r.route.widths, z / r.length);
    const x = W / 2 + offset * (0.6 + 0.4 * q) + base * q * curve - side * w * 0.79;
    const row = rows[i + 7];
    row.x = x;
    row.y = Math.round(y);
    row.w = w;
    row.z = z;
    row.bend = bend;
  }
  for (let i = rows.length - 2; i >= 0; i--) {
    const a = rows[i],
      b = rows[i + 1];
    if (a.y <= b.y || b.y > H) continue;
    function strip(l, h, c) {
      poly(c, b.x + b.w * l, b.y, b.x + b.w * h, b.y, a.x + a.w * h, a.y, a.x + a.w * l, a.y);
    }
    const stripe = Math.floor(a.z / 3) % 2 === 0;
    strip(-1.53, 1.53, stripe ? "#e2b983" : "#edc993");
    strip(-1.09, 1.09, stripe ? coral : cream);
    strip(-1, 1, Math.floor(a.z / 5) % 2 === 0 ? "#425567" : "#45596a");
    for (const s of [-1, 1]) {
      strip(0.925 * s, 0.945 * s, cream);
      strip(0.5 * s, 0.72 * s, "#1935491c");
      if (stripe) strip(0.313 * s, 0.333 * s, "#ffffff9c");
    }
    if (a.z > r.launch - 10 && a.z <= r.launch) {
      strip(-1, 1, Math.floor(a.z / 2) % 2 ? gold : coral);
      strip(-0.88, 0.88, "#783b25a0");
      for (const side of [-1, 1]) {
        const lane = ((r.launch - a.z) % 4) / 4;
        strip(side * lane * 0.82, side * (lane + 0.26) * 0.82, cream);
      }
    } else if (a.z > r.launch && a.z < r.launch + r.span) {
      strip(-1, 1, "#bc885e");
      if (a.z % 4 === 0) strip(-1, 1, "#f0c894");
    }
    if (!garage && (a.z === r.length || a.z === r.length - 1 || a.z === 0 || a.z === 1)) {
      for (let j = -10; j < 10; j++) strip(j / 10, (j + 1) / 10, (j + a.z) % 2 ? ink : cream);
    }
  }
  const objects = [];
  for (let j = rows.length - 1; j >= 0; j--) {
    const a = rows[j];
    if (a.z % 9 === 0 && a.z > pos - 3) {
      for (const s of [-1, 1]) {
        const x = a.x + s * a.w * 1.3;
        if (x < -0.5 * a.w || x > W + 0.5 * a.w) continue;
        local(x, a.y, a.w / 109);
        prop(r.course, Math.floor(a.z / 9) + 1, s, a.bend);
        ctx.restore();
      }
    }
  }
  if (!garage) {
    roadside(r, objects);
    const visible = (z) => z - pos >= -2.8 && z - pos <= 128;
    for (const b of r.bots) if (visible(b.z)) objects.push({ z: b.z, x: b.x, bot: b });
    for (const d of r.drops) {
      if (d.z - pos > 128) break;
      if (!d.used && visible(d.z)) objects.push(d);
    }
    if (visible(r.length)) objects.push({ z: r.length, x: 0, finish: true });
    objects.sort((a, b) => b.z - a.z);
    for (const o of objects) {
      const d = o.z - pos;
      const index = o.z - Math.floor(pos) + 7,
        i = Math.floor(index);
      const a = rows[i],
        b = rows[i + 1],
        f = index - i;
      const w = a.w + (b.w - a.w) * f,
        x = a.x + (b.x - a.x) * f + o.x * w * 0.79,
        y = a.y + (b.y - a.y) * f;
      if (o.baba !== undefined) {
        projectBoard(o, x, y, w, d);
      } else if (o.finish) {
        local(x, y, w / 100);
        rect(-111, -91, 6, 91, ink);
        rect(105, -91, 6, 91, ink);
        rect(-111, -99, 222, 26, ink);
        label("FINISH", 0, -85, 18, cream);
        for (const s of [-1, 1])
          for (let j = 0; j < 6; j++) rect(s * (49 + 9 * j), -96 + (j % 2) * 10, 9, 10, cream);
        ctx.restore();
      } else if (o.bot) {
        kart(o.bot.ride, x, y, w / 212, 0, false, false, t, 0, flight(r, o.z), 0,
          o.z / r.length, moving && !quiet(r, o.z));
      } else {
        local(x, y, w / 137);
        pickup(o, t);
        ctx.restore();
      }
    }
  }
  const kartSize = garage ? Math.min(H * (portrait ? 0.00205 : 0.0046), W * 0.0045) : base / 212;
  const kx = W / 2 + offset,
    ky = ground;
  if (!garage && r.charge > 0.1) {
    const c = r.charge >= 1.55 ? "#ff55ba" : r.charge >= 0.85 ? gold : "#52e6fa";
    for (let i = 0; i < 14; i++) {
      const a = noise(i + t * 0.00001),
        s = i % 2 ? 1 : -1;
      const y = ky + ((t * 65 + i * 2) % 25) * kartSize;
      line(
        c,
        2 * kartSize,
        kx + s * (21 + 22 * a) * kartSize,
        y,
        kx + s * (24 + 24 * a) * kartSize,
        y + 6 * kartSize,
      );
    }
  }
  kart(
    r.ride,
    kx,
    ky,
    kartSize,
    garage ? -0.43 : r.steer * (r.charge ? 0.96 : 0.46),
    !garage && r.boost > 0,
    r.shield > 0,
    t,
    level,
    garage ? 0 : r.air,
    r.trick,
    garage ? 0 : r.z / r.length,
    moving,
  );
  if (r.boost > 0 && !garage && moving) {
    for (let i = 0; i < 20; i++) {
      const s = i % 2 ? 1 : -1,
        y = H * ((t * 1.5 + noise(i)) % 1);
      const x = W * 0.5 + s * W * (0.32 + noise(i + 40) * 0.18);
      line("#fffc", W * 0.002, x, y, x + s * W * 0.055, y + (y - horizon) * 0.18);
    }
  }
}
