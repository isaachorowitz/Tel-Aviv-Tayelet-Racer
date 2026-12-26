import { key, token, remember, request } from "./api.js";
import * as ui from "./views.js";
import { replay } from "./ghost.js";

const view = document.querySelector("#view");
const query = () => new URLSearchParams(location.search);
const selection = ui.boardSelection(query());
let shownUrl = location.href;
function updateBoard() {
  // Keep refresh and copied links in sync without adding a history entry for every filter.
  history.replaceState(history.state, "", "?" + ui.boardParams(selection) + "#boards");
  shownUrl = location.href;
  load();
}
let reader, busy = false, expiry;
const invites = new Map();
function page() {
  const route = location.hash.slice(1);
  if (!route && query().has("challenge")) return "challenge";
  return ["profile","tournaments","partners","stats"].includes(route) || route.startsWith("office/") ? route : "boards";
}
const validId = id => /^[a-f0-9]{16}$/.test(id);

function message(parent, text) {
  const status = parent.querySelector(":scope > .notice") || document.createElement("p");
  status.className = "notice";
  status.setAttribute("role","status");
  status.textContent = text;
  parent.append(status);
}

function reason(error) {
  return error.constructor === Error ? error.message : "Couldn’t connect to Race Club. Check your connection and try again.";
}

async function load() {
  reader?.abort();
  clearTimeout(expiry);
  reader = new AbortController();
  const {signal} = reader;
  const route = page(), office = route.startsWith("office/");
  const tab = office ? "tournaments" : route === "stats" ? "partners" : route;
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === "#" + tab) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  const read = (path, auth = false) => request(path,{auth,signal});
  const show = html => { if (!signal.aborted) view.innerHTML = html; };
  const isBoard = route === "boards";
  if (route === "partners") return show(ui.partners);
  if (!token() && (office || ["profile","tournaments"].includes(route) || (isBoard && selection.scope === "friends"))) {
    return show(isBoard ? ui.board(selection,null,true) : ui.welcome());
  }
  const active = document.activeElement;
  const focus = active?.dataset.scope ? `[data-scope="${active.dataset.scope}"]` : active?.matches(".filters select") ? `select[name="${active.name}"]` : null;
  show(isBoard ? ui.board(selection,null) : '<article role="status">Loading…</article>');
  if (focus) view.querySelector(focus)?.focus({preventScroll:true});
  try {
    if (route === "stats") show(ui.dashboard(await read("stats")));
    else if (route === "challenge") {
      const id = query().get("challenge");
      if (!validId(id)) throw new Error("This challenge link is incomplete. Ask for a new link.");
      const data = await read("challenge/" + id);
      if (signal.aborted) return;
      show(ui.challenge(data));
      if (data.ghost.length) replay(view.querySelector("#ghost"), data.ghost);
    } else if (office) {
      const id = route.slice(7);
      if (!validId(id)) throw new Error("Open a tournament from your tournament list.");
      show(ui.office(await read("office/" + id,true),invites.get(id)));
    } else if (route === "tournaments") show(ui.tournaments(await read("me",true),selection));
    else if (route === "profile") show(ui.profile(await read("me",true)));
    else {
      const params = ui.boardParams(selection);
      const data = await read("board?" + params,selection.scope === "friends");
      if (signal.aborted) return;
      const filled = document.createElement("div");
      filled.innerHTML = ui.board(selection,data);
      for (const selector of ["#times",".score"]) {
        const target = view.querySelector(selector);
        if (target) target.replaceWith(filled.querySelector(selector));
        else return show(ui.board(selection,data));
      }
    }
  } catch (error) {
    if (signal.aborted) return;
    if (!token() && (office || route === "profile" || route === "tournaments" || (isBoard && selection.scope === "friends"))) {
      show(isBoard ? ui.board(selection,null,true) : ui.welcome());
      return message(view,reason(error));
    }
    if (isBoard) {
      const times = view.querySelector("#times");
      times.replaceChildren();
      message(times,reason(error));
    }
    else {
      show('<article><h2>Race Club</h2><div id="problem"></div><div class="actions"><button data-action="refresh">Try Again</button></div></article>');
      message(view.querySelector("#problem"),reason(error));
      if (route === "stats") view.querySelector(".actions").insertAdjacentHTML("beforeend",'<a class="text" href="/stats" target="_blank" rel="noopener">Sign In</a>');
    }
  }
}

async function copy(button, text) {
  try {
    await navigator.clipboard.writeText(text);
    message(button.parentElement, "Copied");
  } catch {
    const manual = view.querySelector("#manual");
    if (manual) {
      const box = document.createElement("textarea");
      box.readOnly = true;
      box.setAttribute("aria-label","Copy by Hand");
      box.value = text;
      manual.replaceChildren(box);
      box.select();
    }
    message(button.parentElement,"Select the text and copy it manually.");
  }
}

async function act(button, action, data = {}) {
  if (busy) return;
  if (action === "refresh") return load();
  const current = reader;
  busy = true;
  button.disabled = true;
  button.setAttribute("aria-busy","true");
  try {
    if (action === "share") {
      const url = new URL("/club/",location.origin);
      url.searchParams.set("challenge",query().get("challenge"));
      if (navigator.share) {
        try { await navigator.share({title:"Beat My Time · Tayelet Racer",url:url.href}); return; }
        catch (error) { if (error.name === "AbortError") return; }
      }
      return await copy(button,url.href);
    }
    if (action === "inquiry" && token()) void request("inquiry",{body:{},auth:true}).catch(()=>{});
    if (action === "inquiry") return await copy(button, `Hi @iowitz, I’d like to discuss a Tayelet Racer project.\n${data.project} · ${data.where}\n${data.details}`);
    if (action === "copy") return await copy(button,button.dataset.copy);
    const issue = action === "guest" || action === "claim";
    if (data.code) data.code = data.code.trim();
    if (data.id) data.id = data.id.trim().toLowerCase();
    if (action === "office") { data.course = +data.course; data.items = data.items === "1"; }
    if (action === "profile" && !data.team) data.team = null;
    const result = await request(action,{body:data,auth:!issue});
    if (issue || action === "logout") {
      remember(issue ? result.token : null);
      invites.clear();
      return load();
    }
    if (current !== reader) return;
    if (action === "office") invites.set(result.id,result.code);
    if (action === "office" || action === "join") location.hash = "office/" + result.id;
    if (action === "link") {
      const pair = view.querySelector("#pair");
      const code = document.createElement("code");
      code.textContent = result.code;
      pair.replaceChildren(code);
      message(pair,"Expires at " + new Date(result.expires).toLocaleTimeString());
      clearTimeout(expiry);
      expiry = setTimeout(() => pair.replaceChildren("Code expired. Get a new code."), Math.max(0,result.expires - Date.now()));
    }
    if (action === "friend" || action === "profile") {
      view.innerHTML = ui.profile(result);
      message(view.querySelector(`form[data-action="${action}"]`),action === "friend" ? (data.remove ? "Friend removed" : "Friend added") : "Profile saved");
    }
  } catch (error) {
    if (current === reader) message(button.parentElement,reason(error));
  } finally {
    busy = false;
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }
}

view.addEventListener("submit",event => {
  event.preventDefault();
  const form = event.target;
  act(event.submitter || form.querySelector("button"),form.dataset.action,Object.fromEntries(new FormData(form)));
});
view.addEventListener("click",event => {
  const button = event.target.closest("button");
  if (!button) return;
  const {scope,action,remove,copy} = button.dataset;
  if (scope && scope !== selection.scope) { selection.scope = scope; updateBoard(); }
  if (action) act(button,action);
  if (remove) act(button,"friend",{id:remove,remove:true});
  if (copy) act(button,"copy");
});
view.addEventListener("change",event => {
  if (!event.target.matches(".filters select") || event.target.form) return;
  if (event.target.name === "course") selection.course = +event.target.value;
  else selection.items = event.target.value === "1";
  updateBoard();
});
// Back can change both the query and the tab, in which case the browser may
// send only popstate. A plain tab change can send both events for one URL.
function navigate() {
  if (shownUrl === location.href) return;
  shownUrl = location.href;
  Object.assign(selection, ui.boardSelection(query()));
  document.querySelector("main").scrollTop = 0;
  load();
}
window.addEventListener("popstate",navigate);
window.addEventListener("hashchange",navigate);
window.addEventListener("storage",event => {
  if (event.key === key || !event.key) { invites.clear(); load(); }
});
window.addEventListener("pageshow",event => { if (event.persisted) load(); });
load();
