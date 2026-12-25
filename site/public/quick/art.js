"use strict";
// All scenery and vehicles are drawn in local coordinates. The skyline is cached
// separately so the race loop only projects the road and nearby objects.
const ink = "#092d3e",
  cream = "#fff7dc",
  gold = "#ffcc39",
  coral = "#ff573e";
const skies = [
  ["#26b9e2", "#ffe1a2", "#3bbfc5", "#fff1be"],
  ["#f88e77", "#ffde9d", "#ffbe74", "#ffddaa"],
  ["#5587dc", "#ffcf91", "#23b2b0", "#ffda91"],
  ["#75b4e8", "#fff0bf", "#729b70", "#acc46c"],
  ["#ea704d", "#ffd982", "#ac6f62", "#e4b477"],
  ["#427cc6", "#fac6a1", "#38a8be", "#79a96a"],
  ["#34bdd1", "#ffe59a", "#73a485", "#a9c76c"],
  ["#fb7f7f", "#ffdb8a", "#18b8cf", "#ffcd88"],
  ["#9063b4", "#ffd39a", "#5ed4cc", "#f7e2ac"],
  ["#5282cb", "#ffe39b", "#588d83", "#c8b364"],
];
let ctx, W, H, horizon, sky, skyKey;
function rect(x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x, y, w, h);
}
function oval(x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.ellipse(x, y, w, h, 0, 0, Math.PI * 2);
  ctx.fill();
}
function poly(color, ...p) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(p[0], p[1]);
  for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]);
  ctx.closePath();
  ctx.fill();
}
function line(color, size, ...p) {
  ctx.strokeStyle = color;
  ctx.lineWidth = size;
  ctx.beginPath();
  ctx.moveTo(p[0], p[1]);
  for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]);
  ctx.stroke();
}
function label(t, x, y, size, color) {
  ctx.font = "bold " + size + "px Rubik, sans-serif";
  ctx.fillStyle = color;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(t, x, y);
}
function local(x, y, s) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s, s);
}
function noise(i) {
  return Math.abs(Math.sin(i * 43.424 + 27.3) * 10001) % 1;
}
function building(x, y, w, h, i, white = false) {
  const c = white ? cream : ["#ffe5bc", "#ffb685", "#fae2ce", "#ffe3a0"][Math.abs(i) % 4];
  rect(x, y - h, w, h, c);
  rect(x + w * 0.7, y - h, w * 0.3, h, white ? "#d2c7af" : "#c58c7e");
  for (let j = 5; j < h - 2; j += 9) {
    rect(x + 2, y - h + j, w * 0.56, 4, "#356070");
    rect(x + w * 0.75, y - h + j, w * 0.2, 4, "#4e7580");
    if (white) rect(x - 2, y - h + j + 4, w * 0.76, 2, "#fff");
  }
  rect(x + w * 0.15, y - h - 4, w * 0.4, 4, c);
}
function sail(x, y, s) {
  local(x, y, s);
  poly(cream, 0, -35, -14, -4, 0, -4);
  poly(coral, 2, -29, 12, -4, 2, -4);
  poly(ink, -17, -2, 17, -2, 10, 3, -12, 3);
  ctx.restore();
}
function skyline(id) {
  const key = [W, H, id, horizon].join("/");
  if (skyKey === key) return;
  skyKey = key;
  sky = document.createElement("canvas");
  sky.width = W;
  sky.height = H;
  const main = ctx;
  ctx = sky.getContext("2d");
  const [top, low, sea, ground] = skies[id];
  const grad = ctx.createLinearGradient(0, 0, 0, horizon);
  grad.addColorStop(0, top);
  grad.addColorStop(1, low);
  rect(0, 0, W, horizon + 2, grad);
  const unit = Math.min(H, W * 1.2) / 620;
  const sx = W * 0.73,
    sy = horizon * 0.46;
  oval(sx, sy, 46 * unit, 46 * unit, "#ffefaa");
  for (let i = 0; i < 10; i++) {
    const x = noise(i) * W,
      y = (0.12 + noise(i + 1) * 0.6) * horizon;
    oval(x, y, (19 + noise(i + 10) * 74) * unit, 3 * unit, "#ffffff60");
  }
  rect(0, horizon, W, H, ground);
  local(0, horizon, unit);
  const span = W / unit;
  if (id === 4) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, -horizon / unit, span, horizon / unit + 2);
    ctx.clip();
    for (let i = -1; i < span / 150 + 2; i++) oval(i * 150, -2, 178, 68 + noise(i) * 58, "#b97e63");
    for (let i = -1; i < span / 130 + 2; i++) oval(i * 130, 0, 145, 44 + noise(i + 41) * 35, "#a09a65");
    for (let row = 0; row < 3; row++)
      for (let i = -1; i < span / 36 + 2; i++) {
        const x = i * 36 + row * 9,
          y = -42 + row * 24 + Math.sin(x / 62) * 11,
          h = 17 + noise(i + row * 11) * 19;
        if (i % 5 === 0) oval(x + 14, y - h, 12, 10, "#ecd09d");
        rect(x, y - h, 37, h + 16, row === 1 ? "#f1cea1" : "#ffdfaf");
        rect(x + 27, y - h, 10, h + 16, "#c5936d");
        rect(x - 1, y - h, 39, 3, cream);
        for (const a of [5, 17]) {
          oval(x + a + 2, y - h + 9, 2.5, 3, "#865844");
          rect(x + a, y - h + 9, 4, 6, "#865844");
        }
      }
    ctx.restore();
  }
  if ([3, 5, 7, 8, 9].includes(id)) {
    for (let i = -1; i <= span / 120 + 1; i++) {
      const x = i * 120,
        h = 40 + noise(i) * 85;
      const red = id === 7 || id === 8 || id === 4;
      poly(red ? "#c67064" : "#5a858e", x - 125, 0, x, -h, x + 150, 0);
      poly(red ? "#ef9969" : "#91ac89", x - 125, 0, x, -h, x - 29, -h * 0.38, x + 13, 0);
    }
  }
  if ([0, 2, 5, 7, 8].includes(id)) {
    rect(0, -20, span, 380, sea);
    for (let i = 0; i < 90; i++)
      rect(noise(i) * span, -15 + noise(i + 112) * 200, 7 + noise(i + 21) * 55, 2, "#ffffff65");
    if (id !== 8) for (let i = 0; i < 4; i++) sail(span * (0.08 + i * 0.22), i * 7, 0.7 + noise(i));
  }
  if (![4, 7, 8].includes(id)) {
    for (let i = 0; i < span / 34 + 1; i++) {
      const x = i * 34;
      if ((id === 0 || id === 2 || id === 5) && x < span * 0.57) continue;
      const h = (id === 4 || id === 3 ? 28 : 45) + noise(i + id) * (id === 4 || id === 3 ? 29 : 100);
      building(x, 7, 34, h, i, id === 6);
    }
  }
  local(span * 0.69, 3, 1);
  switch (id) {
    case 0:
    case 1:
    case 2:
      // Tel Aviv's round, square and triangular towers.
      for (let i = 0; i < 3; i++) {
        const h = [144, 105, 128][i],
          x = i * 38;
        rect(x, -h, 33, h, "#3b7b95");
        rect(x, -h, 9, h, "#79ced3");
        if (i === 0) oval(x + 16, -h, 17, 4, "#d4fafa");
        if (i === 2) poly("#91d2d2", x, -h, x + 33, -h - 14, x + 33, -h);
        for (let j = 6; j < h; j += 6) rect(x, -h + j, 33, 1.7, "#b1e2db");
      }
      break;
    case 3:
      for (const x of [-42, 0, 42]) {
        rect(x - 16, -93, 32, 93, cream);
        oval(x, -92, 19, 19, "#2f806f");
        poly("#286355", x - 19, -94, x, -127, x + 19, -94);
        rect(x - 2, -136, 4, 15, gold);
      }
      break;
    case 4:
      rect(-100, -66, 200, 66, "#e5b97b");
      for (let x = -100; x < 100; x += 18) rect(x, -78, 10, 13, "#e5b97b");
      rect(-30, -114, 60, 114, "#f8d496");
      rect(-28, -87, 56, 5, "#bc794f");
      oval(0, -36, 16, 21, "#764846");
      rect(-16, -36, 32, 36, "#764846");
      break;
    case 5:
      oval(0, -109, 26, 30, gold);
      rect(-31, -110, 62, 62, cream);
      rect(-2, -148, 4, 13, cream);
      for (let i = 0; i < 6; i++) {
        rect(-34 + i * 12, -94, 7, 33, "#526975");
        rect(-45 - i * 12, -53 + i * 10, 90 + i * 24, 10, i % 2 ? cream : "#327965");
      }
      break;
    case 6:
      building(-55, 2, 100, 121, 3, true);
      for (let i = 0; i < 4; i++) {
        oval(-50, -106 + i * 28, 22, 6, cream);
        rect(-50, -112 + i * 28, 64, 12, cream);
      }
      break;
    case 7:
      for (let i = 0; i < 6; i++) building(i * 20 - 50, 0, 22, 125 - i * 17, i, true);
      break;
    case 8:
      for (let i = 0; i < 8; i++) oval(-span * 0.72 * noise(i), noise(i + 4) * 71, 50, 6, cream);
      break;
    case 9:
      for (let i = 0; i < 6; i++) rect(i * 45 - 130, -82, 7, 82, "#f4d5a0");
      rect(-157, -90, 284, 11, cream);
      rect(-157, -81, 284, 4, "#805958");
      break;
  }
  ctx.restore();
  ctx.restore();
  ctx = main;
}
function palm() {
  poly("#8d5531", -4, 0, 3, 0, 9, -78, 4, -79);
  line("#e1a25d", 2, 1, -8, 6, -71);
  for (let i = 0; i < 7; i++) {
    ctx.save();
    ctx.translate(6, -75);
    ctx.rotate(-2.3 + i * 0.75);
    poly(i % 2 ? "#11735c" : "#249766", 0, 0, -10, -25, 0, -41, 13, -48, 4, -38, 6, -30, 1, -31, 6, -20);
    ctx.restore();
  }
  oval(1, -74, 5, 5, "#633f2f");
}
function prop(course, i, side, bend) {
  if (i % 5 === 0 && Math.abs(bend) > 0.28) {
    rect(-2, -30, 4, 30, ink);
    rect(-16, -53, 32, 27, cream);
    ctx.scale(Math.sign(bend), 1);
    poly(coral, -10, -51, 0, -51, 12, -40, 0, -28, -10, -28, 2, -40);
    return;
  }
  if (course === 8 || (course === 7 && side > 0)) {
    const c = course === 8 ? "#fff5d4" : "#bb5c48";
    poly(c, -27, 0, -18, -30, 7, -44, 24, -9, 34, 0);
    poly("#dda574", 7, -44, 24, -9, 34, 0, 1, 0);
    return;
  }
  if (course === 4) {
    rect(-21, -61, 42, 61, "#ffe0a7");
    rect(5, -61, 16, 61, "#cb855a");
    for (let j = 0; j < 3; j++) rect(-21 + j * 16, -70, 10, 10, "#ffe0a7");
    oval(-7, -30, 6, 10, "#9a624a");
    rect(-13, -30, 12, 29, "#9a624a");
    return;
  }
  if (course === 3 || course === 9 || (course === 6 && i % 2)) {
    rect(-3, -28, 6, 28, "#754331");
    oval(0, -55, 21, 38, "#206753");
    oval(-5, -64, 16, 29, "#428d5e");
    return;
  }
  if ((course === 1 || course === 6 || course === 5) && i % 3 === 0) {
    building(-23, 0, 46, 97, i, course === 6);
    return;
  }
  if (side === -1 && i % 3 === 1) {
    rect(-2, -37, 4, 37, ink);
    oval(0, -38, 29, 8, coral);
    poly(cream, -10, -33, 0, -47, 12, -33);
    return;
  }
  palm();
}
// Six closed vehicles. Props use race distance or the display clock only.
function paradeCar(id, color, time, progress, moving) {
  const steel = "#7494a4", glass = "#22506b", shine = "#50859c";
  const clock = moving ? time : 0;
  const cab = (roof, top, width, bottom) => {
    poly(ink, -roof, top, roof, top, width, bottom, -width, bottom);
    poly(color, 2 - roof, top + 2, roof - 2, top + 2, width - 3, bottom, 3 - width, bottom);
    poly(glass, 5 - roof, top + 6, roof - 5, top + 6, width - 7, bottom - 3, 7 - width, bottom - 3);
    poly(shine, 8 - roof, top + 6, 17 - roof, top + 6, 6 - roof, bottom - 3, 8 - width, bottom - 3);
    rect(3 - roof, top + 2, roof * 2 - 6, 2, cream);
  };
  const body = (width, top) => {
    poly(ink, -width, top, width, top, width - 3, -6, 3 - width, -6);
    poly(color, 3 - width, top + 2, width - 3, top + 2, width - 5, -12, 5 - width, -12);
    rect(4 - width, top + 3, width * 2 - 8, 2, cream);
    rect(5 - width, -11, width * 2 - 10, 3, steel);
    for (const a of [-1, 1]) {
      const x = a * (width - 12);
      rect(x - 6, -23, 12, 9, ink);
      rect(x - 5, -22, 10, 5, "#db284d");
      rect(x - 4, -22, 8, 2, "#ffac74");
    }
    rect(-12, -24, 24, 13, ink);
    rect(-10, -23, 20, 10, gold);
    label(String(id + 1), 0, -17, 9, ink);
  };
  if (id === 16) {
    cab(35, -81, 38, -32);
    body(39, -35);
    for (let i = 0; i < 4; i++) {
      const x = (i % 2 ? 1 : -1) * 15, y = i < 2 ? -65 : -46;
      const lamp = (i - 1.5) * 16;
      rect(lamp - 6, -85, 12, 5, ink);
      rect(lamp - 4, -84, 8, 3, Math.floor(clock * 3) % 4 === i ? cream : gold);
      local(x, y, 1);
      ctx.rotate(Math.sin(clock * 4 + i * 2) * 1.1);
      oval(0, 0, 9, 9, [gold, cream, coral, "#66edff"][i]);
      oval(0, 0, 6, 6, ink);
      line(cream, 2, -6, -2, 0, 0, 6, -2);
      line(cream, 2, 0, 0, 0, 6);
      ctx.restore();
    }
    for (const side of [-1, 1]) {
      rect(side * 38 - 6, -65, 12, 4, ink);
      rect(side * 43 - 4, -69, 8, 14, ink);
      rect(side * 43 - 2, -67, 4, 9, color);
    }
  } else if (id === 17) {
    cab(24, -55, 37, -30);
    body(43, -32);
    for (const side of [-1, 1]) {
      line(ink, 2, side * 27, -31, side * 38, -62);
      poly(gold, side * 37, -61, side * 48, -55, side * 34, -50);
      line(ink, 3, side * 9, -58, side * 13, -69, side * 20, -72);
      oval(side * 20, -72, 5, 4, ink);
      oval(side * 21, -73, 3, 2, steel);
    }
    poly(ink, -18, -62, 18, -62, 12, -31, -12, -31);
    poly("#925032", -15, -60, 15, -60, 10, -33, -10, -33);
    rect(-19, -62, 38, 4, gold);
    oval(0, -46, 10, 10, gold);
    label("1", 0, -45, 16, ink);
  } else if (id === 18) {
    cab(16, -62, 28, -35);
    body(34, -37);
    for (const side of [-1, 1]) {
      line(ink, 5, side * 21, -42, side * 31, -28, side * 32, -12);
      line(steel, 2, side * 21, -42, side * 31, -28);
    }
    // Three pairs of bolt-on fenders peel away one by one before the finish.
    for (let i = 0; i < 6; i++) {
      const side = i % 2 ? 1 : -1, row = Math.floor(i / 2);
      const phase = clamp((progress - (i + 1) / 7) * 35, 0, 1);
      if (phase === 1 || (phase && !moving)) continue;
      local(side * (24 + row * 5 + 23 * phase), -58 + row * 14 + phase * 51, 1 - phase * .65);
      ctx.rotate(side * (.25 + phase * 5));
      ctx.globalAlpha *= 1 - phase;
      rect(-9, -6, 18, 13, ink);
      rect(-7, -4, 14, 9, row === 1 ? gold : color);
      rect(-6, -3, 12, 2, cream);
      oval(0, 1, 2, 2, ink);
      ctx.restore();
    }
  } else if (id === 19) {
    cab(24, -68, 30, -34);
    body(38, -37);
    for (const side of [-1, 1]) {
      local(side * 19, -34, 1);
      ctx.rotate(side * -.21);
      rect(-22, -8, 44, 16, ink);
      for (let x = -20; x < 16; x += 12)
        poly(gold, x, 5, x + 6, 5, x + 11, -5, x + 5, -5);
      ctx.restore();
    }
    oval(0, -54, 14, 14, ink);
    oval(0, -54, 12, 12, "#ec3745");
    rect(-9, -57, 18, 6, cream);
  } else if (id === 20) {
    cab(27, -67, 33, -32);
    body(37, -35);
    rect(-22, -54, 44, 23, ink);
    rect(-19, -52, 38, 17, steel);
    rect(-16, -49, 32, 6, ink);
    rect(-13, -46, 26, 16, cream);
    for (const y of [-43, -39, -35]) rect(-9, y, 18, 2, ink);
    const p = (clock * .78) % 1;
    local(42 * p, -57 - 19 * Math.sin(Math.PI * p), 1);
    ctx.rotate(p * 1.5);
    ctx.globalAlpha *= 1 - p * p;
    rect(-12, -15, 24, 28, ink);
    rect(-10, -13, 20, 24, cream);
    rect(-8, -10, 16, 4, coral);
    // Draw the shekel sign even when the bundled display font lacks the glyph.
    line(ink, 2, -6, 8, -6, -3, 2, -3, 2, 4);
    line(ink, 2, -2, 1, -2, 8, 6, 8, 6, -3);
    ctx.restore();
  } else {
    cab(29, -64, 34, -32);
    body(38, -35);
    rect(-25, -74, 50, 11, ink);
    rect(-22, -72, 44, 7, cream);
    const sweep = Math.sin(clock * 5);
    rect(-22, -72, 18, 7, "#ec2548");
    rect(4, -72, 18, 7, "#2077ff");
    rect(17 * sweep - 3, -72, 6, 6, cream);
    oval(0, -44, 18, 18, ink);
    oval(0, -44, 15, 15, cream);
    local(0, -44, 1);
    ctx.rotate(clock * 2 + .55 + sweep * .55);
    poly(coral, 0, -14, 5, 0, -5, 0);
    poly(ink, 0, 14, 5, 0, -5, 0);
    ctx.restore();
    label("?", 23, -47, 17, cream);
  }
}
function kart(id, x, y, s, lean, boosted, shield, time, level = 0, air = 0, trick = 0, progress = 0, moving = true) {
  const color = rides[id][2],
    narrow = id === 9 || id === 10 || id === 11,
    van = id === 14;
  local(x, y, s);
  oval(0, -1, narrow ? 22 : 44, 7, "#08273560");
  if (air) {
    ctx.translate(0, -4 * air * (1 - air) * 70);
    if (trick) {
      const progress = (air - trick) / (1 - trick);
      ctx.translate(0, -36);
      ctx.rotate(2 * Math.PI * progress);
      ctx.translate(0, 36);
    }
  }
  if (shield) {
    oval(0, -31, 55, 54, "#b6faff66");
    oval(-33, -54, 7, 12, "#ffffffaa");
  }
  if (boosted)
    for (const side of [-1, 1]) {
      const a = side * (narrow ? 6 : 21);
      poly("#fa633e", a - 7, -9, a + 7, -9, a + side * 8, 20 + 8 * Math.sin(time * 37));
      poly(gold, a - 4, -10, a + 4, -10, a + side * 4, 15);
    }
  ctx.transform(1, 0, -lean * 0.22, 1, 0, 0);
  if (id === 13) {
    // Separate powered wheels, anti-tip rollers, rear seat frame and joystick.
    for (const a of [-1, 1]) {
      oval(a * 23, -21, 9, 21, ink);
      oval(a * 23, -21, 5, 15, "#7351ab");
      rect(a * 18 - 2, -59, 4, 46, "#334d62");
      rect(a * 22 - 8, -40, 16, 5, ink);
      rect(a * 22 - 8, -41, 16, 2, color);
      line(ink, 3, a * 13, -16, a * 12, -5);
      oval(a * 12, -4, 4, 4, ink);
      rect(a * 19 - 5, -58, 10, 4, ink);
    }
    rect(25, -54, 3, 15, ink);
    oval(26, -55, 4, 4, coral);
    oval(0, -71, 15, 15, ink);
    oval(0, -72, 13, 13, color);
    rect(-3, -84, 6, 24, cream);
    rect(-19, -62, 38, 49, ink);
    rect(-16, -59, 32, 31, "#713f9d");
    rect(-15, -56, 30, 4, color);
    rect(-15, -33, 5, 5, coral);
    rect(10, -33, 5, 5, coral);
    rect(-9, -25, 18, 10, gold);
    label("14", 0, -19, 9, ink);
    ctx.restore();
    return;
  }
  for (const a of narrow ? [0] : [-30, 30]) {
    const h = id === 10 ? 34 : 23;
    rect(a - 8, -h, 16, h, ink);
    rect(a - 5, -h, 5, h, "#344654");
    for (let j = 0; j < 3; j++) rect(a - 7, -h + ((j * 7 + time * 92) % 21), 14, 2, "#506070");
  }
  if (rides[id][3]) {
    paradeCar(id, color, time, progress, moving);
    ctx.restore();
    return;
  }
  if (!van) {
    const height = id === 9 ? 77 : id === 10 ? 65 : 57;
    rect(-24, -37, 48, 5, ink);
    poly(ink, -20, -20, -16, -height + 12, 16, -height + 12, 20, -20);
    rect(-13, -height + 10, 26, height - 26, color);
    oval(0, -height, 17, 17, ink);
    oval(0, -height - 1, 15, 14, color);
    poly(cream, -5, -height - 14, 1, -height - 15, 6, -height + 11, -2, -height + 11);
    rect(-15, -height + 5, 30, 5, ink);
    rect(-11, -height + 6, 11, 2, "#77d5df");
    if (id === 0 || id === 15) {
      poly(coral, -12, -49, -32, -41, -35, -47, -24, -47, -31, -54);
      oval(-13, -50, 6, 6, coral);
    }
  }
  if (narrow) {
    if (id === 9) {
      rect(-26, -55, 52, 5, ink);
      rect(-20, -53, 40, 3, color);
      for (const a of [-1, 1]) line(ink, 7, a * 8, -38, a * 10, -13, a * 15, -13);
      rect(-18, -13, 36, 5, color);
      rect(-4, -35, 8, 22, color);
    } else if (id === 10) {
      for (const a of [-1, 1]) {
        line(ink, 6, a * 10, -38, a * 18, -28, a * 13, -13 + a * Math.sin(time * 13) * 7);
        line("#328ccc", 4, a * 15, -34, 0, -9);
      }
      poly(gold, -2, -47, 6, -47, 1, -40, 6, -40, -5, -28, -2, -37, -7, -37);
    } else if (id === 11) {
      for (const a of [-1, 1]) {
        line(ink, 3, a * 18, -39, a * 26, -59);
        rect(a * 26 - 5, -60, 10, 6, ink);
      }
      rect(-17, -24, 34, 16, coral);
      rect(-19, -48, 38, 29, ink);
      rect(-17, -46, 34, 24, gold);
      rect(-16, -42, 32, 3, cream);
      rect(-16, -39, 32, 9, coral);
    }
    rect(-6, -19, 12, 5, coral);
    rect(-8, -29, 16, 10, gold);
    label(String(id + 1), 0, -23, 9, ink);
  } else {
    if (van || id === 12 || id === 15) {
      rect(-34, -85, 68, 8, ink);
      rect(-34, -85, 68, 5, color);
      for (const a of [-31, 27]) rect(a, -79, 4, 58, ink);
      if (id === 12) {
        rect(-34, -79, 68, 55, "#007f74");
        rect(-30, -74, 60, 31, ink);
        rect(-26, -70, 52, 21, "#396174");
        rect(-32, -42, 64, 13, gold);
        rect(-32, -33, 64, 4, cream);
      }
      if (id === 15) {
        rect(-39, -87, 78, 6, cream);
        rect(-33, -42, 66, 19, "#02877c");
        rect(-29, -39, 58, 11, ink);
        rect(-24, -36, 48, 5, "#42717b");
      }
      if (van) {
        rect(-33, -80, 66, 63, cream);
        rect(-33, -38, 66, 10, gold);
        rect(-33, -29, 66, 4, coral);
        rect(-12, -92, 24, 8, ink);
        rect(-9, -90, 18, 6, gold);
        rect(-29, -72, 58, 34, ink);
        rect(-26, -68, 25, 22, "#41677d");
        rect(2, -68, 24, 22, "#41677d");
        label("5", 0, -33, 10, ink);
      }
    }
    if (id >= 12) {
      const width = van ? 34 : id === 12 ? 32 : 29;
      rect(-width, -26, width * 2, 20, ink);
      rect(-width, -25, width * 2, 13, van ? cream : "#008172");
      for (const side of [-1, 1]) rect(side * width - 3 - (side === 1 ? 4 : -4), -24, 6, 10, coral);
      rect(-10, -24, 20, 11, gold);
      label(String(id + 1), 0, -18, 9, ink);
      if (id === 15) rect(-30, -12, 60, 3, gold);
      ctx.restore();
      return;
    }
    poly(ink, -34, -28, 34, -28, 29, -5, -29, -5);
    poly(color, -32, -26, 32, -26, 26, -12, -26, -12);
    rect(-29, -26, 58, 4, cream);
    if (id < 9) {
      rect(-34, -36, 68, 7, ink);
      rect(-34, -36, 68, 4, level ? gold : color);
    }
    for (const a of [-23, 14]) {
      rect(a, -22, 10, 6, "#be2639");
      rect(a + 1, -21, 8, 3, "#ff7659");
    }
    rect(-10, -22, 20, 10, gold);
    label(String(id + 1).padStart(2, "0"), 0, -16, 9, ink);
    rect(-26, -9, 52, 4, "#56707b");
    if (level >= 2) for (const a of [-16, 16]) oval(a, -7, 3, 3, gold);
  }
  ctx.restore();
}
function pickup(d, t) {
  oval(0, 0, 16, 4, "#0d355844");
  if (d.kind === "zip") {
    for (const y of [0, -8]) poly(gold, -26, y, 0, y - 9, 26, y, 26, y - 5, 0, y - 14, -26, y - 5);
    return;
  }
  ctx.translate(0, -18 + Math.sin(t * 4 + d.z) * 3);
  if (d.kind === "box") {
    ctx.rotate(Math.sin(t * 3) * 0.12);
    rect(-14, -14, 28, 28, ink);
    rect(-12, -12, 24, 24, "#00ceb9");
    rect(-11, -11, 22, 3, cream);
    label("?", 0, 2, 21, ink);
  } else {
    ctx.scale(0.86 + 0.14 * Math.sin(t * 6), 1);
    oval(0, 0, 12, 13, "#d58324");
    oval(0, -2, 11, 12, gold);
    poly(cream, 0, -12, 3, -6, 10, -5, 5, 0, 6, 7, 0, 4, -6, 7, -5, 0, -10, -5, -3, -6);
  }
}
