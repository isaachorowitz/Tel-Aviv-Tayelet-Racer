// Offline navigation. All route data is rendered by Python as escaped HTML/SVG.
(() => {
  const panel = document.querySelector('#tracker');
  const svg = panel.querySelector('svg');
  const scene = svg.querySelector('#world');
  const dots = [...svg.querySelectorAll('[data-stop]')];
  const rows = [...panel.querySelectorAll('[data-jump]')];
  const mid = Number(scene.dataset.middle);
  let zoom = 1, x = 0, y = 0, drag;
  const point = e => new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
  function draw() {
    scene.classList.toggle('zoomed', zoom>1);
    scene.setAttribute('transform', 'translate(' + x + ' ' + y + ') scale(' + zoom + ')');
    dots.forEach(dot => dot.firstElementChild.setAttribute('transform', 'scale(' + (1/zoom) + ')'));
    svg.querySelector('#scale').style.display = zoom === 1 ? '' : 'none';
    panel.querySelector('output').textContent = zoom.toFixed(1) + '×';
  }
  function scale(k, p = {x:500,y:mid}) {
    const next = Math.max(1, Math.min(64, zoom*k));
    x = p.x - (p.x-x)*next/zoom;
    y = p.y - (p.y-y)*next/zoom;
    zoom = next;
    if (zoom === 1) x = y = 0;
    draw();
  }
  function select(i) {
    zoom = 16;
    const dot = dots[i];
    panel.querySelector('[data-layer="source-line"]').checked = true;
    svg.querySelector('#source-line').style.display = 'inline';
    x = 500 - Number(dot.dataset.x)*zoom;
    y = mid - Number(dot.dataset.y)*zoom;
    rows.forEach((button,j) => button.closest('tr').classList.toggle('selected',j===i));
    dots.forEach((d,j) => d.classList.toggle('active',j===i));
    panel.querySelector('#detail').textContent = rows[i].closest('tr').innerText.replaceAll('\t', ' · ');
    draw();
    panel.scrollIntoView({block:'start'});
  }
  rows.forEach((button,i) => button.onclick = () => select(i));
  dots.forEach((dot,i) => dot.onclick = () => select(i));
  panel.querySelector('#plus').onclick = () => scale(2);
  panel.querySelector('#minus').onclick = () => scale(0.5);
  panel.querySelector('#reset').onclick = () => {
    scale(1/zoom);
    panel.querySelector('#detail').textContent = '';
    panel.querySelectorAll('.selected,.active').forEach(el => el.classList.remove('selected','active'));
  };
  panel.querySelectorAll('[data-layer]').forEach(box => {
    box.onchange = () => svg.querySelector('#'+box.dataset.layer).style.display = box.checked ? 'inline' : 'none';
    box.onchange();
  });
  svg.addEventListener('wheel', e => {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    scale(e.deltaY < 0 ? 1.4 : 1/1.4, point(e));
  }, {passive:false});
  svg.onpointerdown = e => {
    if (e.target.closest('[data-stop]')) return;
    drag = point(e);
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointermove = e => {
    if (!drag) return;
    const p = point(e);
    x += p.x-drag.x; y += p.y-drag.y; drag=p;
    draw();
  };
  svg.onlostpointercapture = svg.onpointercancel = svg.onpointerup = () => {drag=null};
  draw();
})();
