import { time } from "./views.js";

// Use time on the horizontal axis so a lap crossing or a reversal never folds the line.
export function sampleAt(samples, ms) {
  const i = samples.findIndex(point => point[0] >= ms);
  if (i < 0) return samples.at(-1);
  if (!i) return samples[0];
  const [start, along, side] = samples[i - 1], [end, next, lane] = samples[i];
  const fraction = (ms - start) / (end - start);
  return [ms, along + fraction * (next - along), side + fraction * (lane - side)];
}

export function replay(root, samples) {
  const first = samples[0][0], last = samples.at(-1)[0];
  const peak = Math.max(1, ...samples.map(point => Math.abs(point[2])));
  const x = ms => 12 + 456 * (ms - first) / (last - first);
  const y = side => 72 - side * 54 / peak;
  root.innerHTML = `<p>Lane position over time</p>
    <svg viewBox="0 0 480 144" role="img" aria-label="Ghost path relative to the center of the road">
      <path d="M0 72H480" stroke="currentColor" stroke-dasharray="10 12"/>
      <polyline points="${samples.map(([ms,,side]) => x(ms)+","+y(side)).join(" ")}" stroke="var(--lagoon)" stroke-width="4" fill="none"/>
      <circle r="9" fill="var(--sun)" stroke="var(--ink)" stroke-width="3"/>
    </svg>
    <input type="range" min="${first}" max="${last}" value="${first}" aria-label="Replay Time">
    <div class="actions"><button type="button">Play 4×</button><output></output></div>`;
  const dot = root.querySelector("circle"), slider = root.querySelector("input");
  const button = root.querySelector("button"), output = root.querySelector("output");
  let frame;
  function seek(ms) {
    const [t,along,side] = sampleAt(samples,ms);
    dot.setAttribute("cx",x(t));
    dot.setAttribute("cy",y(side));
    slider.value = t;
    slider.setAttribute("aria-valuetext",time(t));
    output.textContent = `${time(t)} · ${Math.round(along)} m`;
  }
  function pause() {
    cancelAnimationFrame(frame);
    frame = null;
    button.textContent = "Play 4×";
  }
  slider.oninput = () => { pause(); seek(+slider.value); };
  button.onclick = () => {
    if (frame) return pause();
    const start = performance.now(), from = +slider.value === last ? first : +slider.value;
    button.textContent = "Pause";
    function tick(now) {
      if (!root.isConnected || document.hidden) return pause();
      const ms = Math.min(last, from + Math.max(0, Math.round((now - start) * 4)));
      seek(ms);
      if (ms === last) pause();
      else frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  };
  seek(first);
}
