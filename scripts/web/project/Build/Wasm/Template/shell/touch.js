// One synchronous sample per game frame. No synthetic keys or canvas events.
(() => {
  const left = 1, right = 2, gas = 4, brake = 8, slide = 16, item = 32, recover = 64, pause = 128, visible = 256;
  const pad = document.createElement("div"), buttons = new Map(), contacts = new Map();
  pad.id = "drive-pad";
  pad.hidden = true;
  pad.setAttribute("role", "group");
  pad.setAttribute("aria-label", "Driving controls");
  let touch = matchMedia("(pointer: coarse)").matches, held = 0, pressed = 0;
  const paint = () => {
    held = 0;
    for (const contact of contacts.values()) held |= contact.action;
    for (const [bit, button] of buttons) button.classList.toggle("down", !!(held & bit));
  };
  const clear = () => {
    contacts.clear();
    pressed = 0;
    paint();
  };
  for (const [bit, name, label] of [
    [left, "Left", "←"], [right, "Right", "→"], [gas, "Gas"], [brake, "Brake"],
    [slide, "Drift"], [item, "Item"], [recover, "Reset"], [pause, "Pause"]
  ]) {
    const button = document.createElement("button");
    button.type = "button";
    button.tabIndex = -1;
    button.className = name.toLowerCase();
    button.setAttribute("aria-label", name);
    button.textContent = label || name;
    pad.append(button);
    buttons.set(bit, button);
    button.addEventListener("pointerdown", e => {
      if (pad.hidden || button.hidden || e.button !== 0) return;
      e.preventDefault();
      e.stopPropagation();
      try { button.setPointerCapture(e.pointerId); } catch { return; }
      contacts.set(e.pointerId, { action: bit, y: e.clientY });
      pressed |= bit & (item | recover | pause);
      paint();
    });
    button.addEventListener("pointermove", e => {
      const contact = contacts.get(e.pointerId);
      if (!contact) return;
      // Slide the steering thumb between arrows. Sliding up on Gas adds drift
      // without lifting the throttle, so two thumbs can steer through a drift.
      let action = contact.action;
      if (bit === left || bit === right) {
        const over = document.elementFromPoint(e.clientX, e.clientY);
        if (over === buttons.get(left)) action = left;
        if (over === buttons.get(right)) action = right;
      } else if (bit === gas) action = gas | (contact.y - e.clientY > 28 ? slide : 0);
      if (action !== contact.action) { contact.action = action; paint(); }
    });
    for (const event of ["pointerup", "pointercancel", "lostpointercapture"]) {
      button.addEventListener(event, e => {
        if (!contacts.delete(e.pointerId)) return;
        e.stopPropagation();
        paint();
        if (event !== "pointerup" && !(held & bit)) pressed &= ~bit;
      });
    }
  }
  for (const event of ["click", "contextmenu", "touchstart", "touchmove", "touchend", "touchcancel"]) {
    pad.addEventListener(event, e => { e.preventDefault(); e.stopPropagation(); }, { passive: false });
  }
  window.addEventListener("pointerdown", e => {
    if (e.pointerType === "touch") touch = true;
    else if (e.pointerType === "mouse" && !contacts.size && !pad.contains(e.target)) touch = false;
  }, true);
  window.addEventListener("keydown", () => { if (!contacts.size) touch = false; }, true);
  for (const event of ["blur", "pagehide", "orientationchange", "ue-error"]) window.addEventListener(event, clear);
  document.addEventListener("visibilitychange", clear);
  document.body.append(pad);
  window.tayeletTouch = (driving, items) => {
    const show = !!driving && touch && !document.hidden && document.body.dataset.cover === "lifted";
    if (pad.hidden !== !show) {
      pad.hidden = !show;
      if (!show) clear();
    }
    if (!show) return 0;
    if (buttons.get(item).hidden !== !items) buttons.get(item).hidden = !items;
    const result = visible | (held & (left | right | gas | brake | slide)) | (pressed & (items ? ~0 : ~item));
    pressed = 0;
    return result;
  };
})();
