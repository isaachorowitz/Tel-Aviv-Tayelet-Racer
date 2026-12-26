export const courses = ["Boardwalk", "Street", "Sea to Street", "Uman", "Jerusalem", "Haifa", "Rothschild", "Eilat", "Dead Sea", "Tel Aviv to Jerusalem"];
const rides = ["Savta Shosh", "Shuki the Lifeguard", "Avi Style", "Motti Falafel", "Gila Matkot", "Dudu Exit", "Noga Waves", "Kobi Express", "Simcha Na Nach", "Lime Scooter", "E-Bike", "Delivery Scooter", "Tuk-Tuk", "Electric Wheelchair", "Sherut Minibus", "Golf Cart",
  "Eisenkot", "Netanyahu", "Bennett", "Liberman", "Golan", "Ben Gvir"];
const portraits = ["savta", "shuki", "avi", "motti", "gila", "dudu", "noga", "kobi", "simcha", "kobi", "noga", "kobi", "motti", "gila", "shuki", "savta",
  "eisenkot", "netanyahu", "bennett", "liberman", "golan", "bengvir"];
const scopes = { all: "Global", friends: "Friends", week: "Weekly", ranked: "Ranked" };
export function boardSelection(query) {
  const scope = query.get("scope");
  return {
    course: /^\d$/.test(query.get("course")) ? Number(query.get("course")) : 0,
    items: query.get("items") !== "0",
    scope: Object.hasOwn(scopes, scope) ? scope : "all",
  };
}

export function boardParams({course,items,scope}) {
  return new URLSearchParams({course,items:+items,scope});
}
const encode = encodeURIComponent;
const mode = items => items ? "Balagan" : "Simulation";
const race = row => `${courses[row.course]} · ${mode(row.items)}`;
const number = value => Number(value).toLocaleString("en-US");
const name = value => `<bdi>${escape(value)}</bdi>`;
const escape = value => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
const option = (key, text, selected) => `<option value="${key}"${key === selected ? " selected" : ""}>${text}</option>`;

export function time(ms) {
  return `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2,"0")}.${String(ms % 1000).padStart(3,"0")}`;
}

export function playLink({course, items, id}) {
  const params = new URLSearchParams();
  if (id) params.set("office", id);
  params.set("course", course);
  params.set("items", items ? "1" : "0");
  return "/play/?" + params;
}

function filters({course, items}) {
  return `<div class="filters">
    <label>Course<select name="course">${courses.map((v,i) => option(i,v,course)).join("")}</select></label>
    <label>Mode<select name="items">${option(1,"Balagan",+items)}${option(0,"Simulation",+items)}</select></label>
  </div>`;
}

function results(rows, scope) {
  const ranked = scope === "ranked", bests = scope === "bests";
  if (!rows.length) return `<p class="empty">${ranked ? "No ranked finishes yet" : bests ? "Finish a race to save your first time" : "No times yet. Set the first one."}</p>`;
  return `<ol class="results">${rows.map((row, index) => {
    const portrait = portraits[row.racer];
    const avatar = portrait ? `<img width="44" height="44" alt="" src="/racers/${portrait}.webp" loading="lazy">` : "";
    const action = row.challenge ? `<a class="small" href="/club/?challenge=${encode(row.challenge)}">${bests ? "Share" : "Race"}</a>` : "";
    return `<li>${bests ? "" : `<strong class="place">${index + 1}</strong>`}
      ${avatar}<div class="driver">${bests ? race(row) : name(row.name)}
      <small>${ranked ? `${number(row.ranked)} ranked ${row.ranked === 1 ? "race" : "races"}` : rides[row.racer]}</small></div>
      <strong>${ranked ? number(row.rating) + " pts" : time(row.ms)}</strong>${action}</li>`;
  }).join("")}</ol>`;
}

export function board(state, data, signedOut = false) {
  const {scope} = state, ranked = scope === "ranked";
  const heading = {all:"Fastest Times", week:"Weekly Championship", friends:"Friends’ Times", ranked:"Ranked Results"}[scope];
  return `<div class="${signedOut ? "stack" : "split"}">
    <article>
      <h2>${heading}</h2>
      <div class="scopes">${Object.entries(scopes).map(([key,value]) => `<button data-scope="${key}" aria-pressed="${key === scope}">${value}</button>`).join("")}</div>
      ${signedOut ? "" : ranked ? "<p>All courses · Public races from the starting grid</p>" : filters(state)}
      ${scope === "week" ? "<p>Best times since Monday at 00:00 UTC</p>" : ""}
      ${signedOut ? welcome() : `
      ${scope === "friends" ? '<a class="text" href="#profile">Manage Friends</a>' : ""}
      <div id="times" aria-live="polite">${data ? results(data.rows, scope) : '<p role="status">Loading standings…</p>'}</div>
      <div class="actions"><a class="go" href="${ranked ? "/play/" : escape(playLink(state))}">${ranked ? "Play Online" : "Race " + courses[state.course]}</a>
      <button data-action="refresh">Refresh</button></div>`}
    </article>
    ${signedOut ? "" : `<aside class="derby">
      <img src="/mixed.webp" alt="Karts racing on the seafront" width="1200" height="800">
      <div><p class="kicker">Ranked Wins</p><h3>Tel Aviv vs Jerusalem</h3>
      <div class="score">${["tlv","jerusalem"].map((team,i) => `<div>${i ? "Jerusalem" : "Tel Aviv"}<strong>${data ? number(data.teams[team]) : "…"}</strong></div>`).join("")}</div>
      <a class="text" href="#profile">Choose Your City</a></div>
    </aside>`}
  </div>`;
}

const claim = `<form data-action="claim" method="post"><label>Device Code<input name="code" required autocomplete="one-time-code" maxlength="16" autocapitalize="off"></label><button>Link This Device</button></form>`;
export function welcome() {
  return `<div class="split join">
    <article><h2>Join Race Club</h2>
    <p>Your racer name, times and challenges are public.</p>
    <button class="go" data-action="guest">Create Profile</button></article>
    <article><h3>Already Racing?</h3><p>Get a code from your profile on the other device.</p>${claim}</article>
  </div>`;
}

export function profile(me) {
  return `<div class="split">
    <div class="stack"><article><h2>${name(me.name)}</h2>
      <div class="metrics">${[["XP",me.xp],["Races",me.races],["Rating",me.rating],["Ranked",me.ranked]].map(([key,n]) => `<div>${key}<strong>${number(n)}</strong></div>`).join("")}</div>
      <form data-action="profile" method="post">
        <label>Public Racer Name<input name="name" dir="auto" value="${escape(me.name)}" required maxlength="16" autocomplete="off"></label>
        <label>City<select name="team">${option("","No Team",me.team || "")}${option("tlv","Tel Aviv",me.team)}${option("jerusalem","Jerusalem",me.team)}</select></label>
        <button class="go">Save Profile</button>
      </form>
    </article>
    <article><h3>Personal Bests</h3>${results(me.bests,"bests")}<a class="text" href="#boards">Find a Race</a></article></div>
    <div class="stack"><article><h3>Friends</h3>
      <p>My Player ID</p><div class="actions"><code>${escape(me.id)}</code><button data-copy="${escape(me.id)}">Copy ID</button></div>
      <form data-action="friend" method="post"><label>Friend’s Player ID<input name="id" autocapitalize="off" required pattern="[A-Fa-f0-9]{16}" maxlength="16" autocomplete="off"></label><button>Add Friend</button></form>
      ${me.friends.map(f => `<div class="actions">${name(f.name)}<button data-remove="${escape(f.id)}">Remove</button></div>`).join("")}
    </article>
    <article><h3>Link a Device</h3>
      <p>Enter a one-time code on your Mac or in another browser. Keep it private.</p>
      <button data-action="link">Get Device Code</button><div id="pair"></div>
      <details><summary>Switch Profiles</summary><p>Linking replaces this device’s profile. Keep another device linked to access it again.</p>${claim}</details>
      <details><summary>Sign Out</summary><p>Without another linked device you’ll lose access to this profile.</p><button data-action="logout">Sign Out Here</button></details>
    </article></div>
  </div>`;
}

export function tournaments(me, selection) {
  return `<div class="split"><div class="stack">
    <article><h2>Private Tournaments</h2>
      <p>Only members see standings. Individual times and challenges stay public.</p>
      ${me.offices.map(o => `<a class="event" href="#office/${encode(o.id)}">${name(o.name)}<small>${race(o)}</small></a>`).join("")}
      <form data-action="join" method="post"><label>Invite Code<input name="code" required autocomplete="off" maxlength="16" autocapitalize="off"></label><button>Join Tournament</button></form>
    </article>
    <article><h3>Live Office Race</h3><p>Invite up to 8 racers to the same room.</p><a class="text" href="/play/?room=new">Start a Room</a></article>
    </div>
    <article><h3>New Tournament</h3>
      <form data-action="office" method="post"><label>Name<input name="name" dir="auto" required maxlength="16"></label>
      ${filters(selection)}<button class="go">Create Tournament</button></form>
    </article></div>`;
}

export function office(event, code) {
  return `<article><a class="text" href="#tournaments">All Tournaments</a>
    <h2>${name(event.name)}</h2><p>${race(event)}</p>
    ${code ? `<p>Share this invite privately. Save the code before leaving.</p>
    <div class="actions"><code>${escape(code)}</code><button data-copy="${escape(code)}">Copy Code</button></div>` : ""}
    ${results(event.rows, "office")}
    <div class="actions"><a class="go" href="${escape(playLink(event))}">Race for Time</a><button data-action="refresh">Refresh</button></div>
  </article>`;
}

export function challenge(row) {
  return `<div class="split"><article>
    <p class="kicker">Time Challenge</p><h2>${name(row.name)}</h2>
    <div class="target">${time(row.ms)}</div>
    <p>${race(row)} · ${rides[row.racer]}</p>
    <div class="actions"><a class="go" href="/play/?challenge=${encode(row.challenge)}">Beat My Time</a>
    <button data-action="share">Share Link</button></div>
    <div id="manual"></div>
    </article><article><h3>Ghost Replay</h3>
    ${row.ghost.length ? '<div id="ghost"></div>' : '<p>No recording for this run</p>'}
    </article></div>`;
}

export const partners = `<div class="split"><article>
  <h2>Sponsor a Track</h2><p>Pick a course and a date range for trackside artwork or a sponsored challenge.</p>
  <img class="photo" src="/street.webp" alt="The Street course along the Tel Aviv beachfront" width="1200" height="800">
  <a class="text" href="#stats">Sponsor Dashboard</a>
</article><article>
  <h3>Sponsorship Inquiry</h3>
  <form data-action="inquiry" method="post">
    <label>Project<select name="project"><option>Track Sponsorship</option><option>Branded Ride</option><option>Office Race</option><option>Branded Event</option><option>Sponsored Daily Challenge</option><option>Race Night</option><option>Branded Paint or Outfit</option><option>Custom Map Commission</option></select></label>
    <label>Course or Location<input name="where" maxlength="80" required dir="auto"></label>
    <label>Dates and Details<textarea name="details" rows="3" maxlength="360" required dir="auto"></textarea></label>
    <button class="go">Copy Inquiry</button>
  </form><div id="manual"></div>
  <p>Share your inquiry with <a href="https://x.com/iowitz" rel="noreferrer">@iowitz on X</a>.</p>
</article></div>`;

export function dashboard({courses: stats, contacts=[], passes=[]}) {
  return `<article><h2>Sponsor Dashboard</h2>
    <p>Players’ devices report sign visibility. A matched run also has at least one second of recorded driving near a sign and one second of reported visibility. This cannot verify who saw it.</p>
    <p>Inquiry actions count one copy request per completed Race Club run within a day. They do not confirm a message was sent.</p>
    ${stats.length ? `<div class="reports">${stats.map(row => `<div><h3>${courses[row.course]}</h3>
      <dl>${[["Starts",number(row.starts)],["Finishes",number(row.finishes)],["Runs With Visibility",number(row.visibleRuns)],["Visible Time",number(row.visibleMs / 1000) + " s"],["Matched Runs",number(passes.find(r=>r.course===row.course)?.runs??0)],["Inquiry Actions",number(contacts.find(r=>r.course===row.course)?.inquiries??0)]].map(([label,value]) => `<dt>${label}</dt><dd>${value}</dd>`).join("")}</dl></div>`).join("")}</div>` : "<p>No course activity yet</p>"}
    <a class="text" href="#partners">Back to Sponsors</a></article>`;
}
