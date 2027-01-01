const $ = (s) => document.querySelector(s),
  main = $("main"),
  modal = $("dialog");
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (k) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        k
      ],
  );
const icon = (k) =>
  '<svg class="ico" aria-hidden="true"><use href="/static/art/icons.svg#' +
  k +
  '"/></svg>';
const btn = (action, text, ic, cls = "link", value = "") =>
  '<button type="button" class="' +
  cls +
  '" data-act="' +
  action +
  '" data-value="' +
  esc(value) +
  '">' +
  (ic ? icon(ic) : "") +
  esc(text) +
  "</button>";
const ext = (url, text) =>
  '<a class="link" target="_blank" rel="noopener" href="' +
  esc(url) +
  '">' +
  esc(text) +
  icon("arrow-up-right") +
  "</a>";
const routes = ["explore", "catalogue", "evaluation", "method"];
document
  .querySelectorAll("nav a")
  .forEach((a, i) =>
    a.insertAdjacentHTML(
      "afterbegin",
      icon(["compass", "library", "chart-no-axes-column", "workflow"][i]),
    ),
  );
const id = () =>
  "Reader " +
  crypto.getRandomValues(new Uint32Array(1))[0].toString(16).padStart(8, "0");
function saved(k, init) {
  try {
    return JSON.parse(localStorage.getItem(k)) ?? init;
  } catch {
    return init;
  }
}
function persist(k, v) {
  try {
    localStorage.setItem(k, JSON.stringify(v));
  } catch {}
}
let page,
  seq = 0,
  topic = "",
  strict = false,
  reader = saved("fn-reader", id()),
  age = 12,
  safe = false,
  recents = saved("fn-recent", []),
  run,
  seen = new Map(),
  delivery = 0,
  active = [],
  checks = new Map(),
  pending = false,
  autoFetch = false;
const features = [
  ["Saturn", "Astronomy"],
  ["Volcano", "Geology"],
  ["Moon", "Astronomy"],
  ["Jellyfish", "Marine life"],
];
const samples = [
  "Octopus",
  "Saturn",
  "Moon",
  "Volcano",
  "Jellyfish",
  "Mercury",
  "Cow",
  "Python",
  "Penguin",
  "Godzilla",
  "Bangalore",
  "Ganesha",
];
const gates = {
  true: "Source support",
  safe: "Safety",
  fun: "Interest",
  age: "Age fit",
  clear: "Clarity",
  neutral: "Neutrality",
  new: "Novelty",
  independent: "Outside support",
};
async function api(url, data) {
  const r = await fetch(
    url,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const b = await r.json().catch(() => null);
  if (!r.ok || !b)
    throw Error(
      typeof b?.detail === "string"
        ? b.detail
        : r.status === 422
          ? "Use a topic with letters or numbers and a valid reader ID."
          : "The service is unavailable. Try again shortly.",
    );
  if (url === "/fetch") {
    const duration = r.headers.get("server-timing")?.match(/app;dur=([0-9.]+)/);
    if (duration) b.serverMs = Number(duration[1]);
  }
  return b;
}
const report = () => api("/static/measurements.json");
function popup(title, body) {
  modal.innerHTML =
    '<div class="between"><h2>' +
    esc(title) +
    "</h2>" +
    btn("close", "Close", "x") +
    "</div>" +
    body;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
modal.onclick = (e) => {
  if (e.target === modal) modal.close();
};
function form(cat = false) {
  return `<form id="query">
 ${cat ? `<button type="button" class="reader-toggle" aria-controls="settings" aria-expanded="false" data-act="settings"></button><div id="settings" class="settings"><label>Reader ID<input id="reader" required maxlength="80" value="${esc(reader)}"></label>${btn("new", "New reader", "user-round", "btn")}<label>Age<select id="age">${[6, 7, 8, 9, 10, 11, 12].map((a) => "<option " + (age === a ? "selected" : "") + ">" + a + "</option>").join("")}</select></label><label>Safety<select id="safe"><option>Standard</option><option ${safe ? "selected" : ""}>Strict</option></select></label>${btn("history", "History", "history", "btn")}</div>` : ""}
 <div class="search">${icon("search")}<input id="topic" aria-label="Topic" list="ideas" autocomplete="off" maxlength="64" placeholder="Enter a topic" value="${esc(topic)}" required>
 <button class="btn primary"><b>${cat ? "Fetch" : "Generate"}<span> facts</span></b>${icon("arrow-right")}</button></div>
 <datalist id="ideas">${[...new Set([...recents, ...samples])].map((t) => '<option value="' + esc(t) + '"></option>').join("")}</datalist>
 <div class="option"><label class="switch"><input type="checkbox" role="switch" id="independent" ${strict ? "checked" : ""}>Require independent sources</label><button type="button" aria-label="About independent sources" class="help" data-act="help">${icon("circle-help")}</button>${cat ? "" : btn("surprise", "Surprise me", "shuffle", "surprise")}</div>
 </form>`;
}
const hardCases = [
  ["Mercury", "Ambiguous"],
  ["Godzilla", "Fiction"],
  ["Ganesha", "Belief"],
  ["Cow", "Synonym"],
  ["Zorvathia", "Empty"],
];
function hardCaseStrip(cat = false) {
  return `<section class="hard-cases" aria-label="Test hard cases"><div class="hard-head"><h3>Test hard cases</h3><p>Check disambiguation, fiction, neutrality, synonym matching, and empty topics.</p></div><div class="hard-list">${hardCases.map(([name, tag]) => `<button type="button" class="hard-chip" data-act="${!cat && name === "Zorvathia" ? "empty" : "pick"}" data-value="${esc(name)}"><span>${esc(name)}</span><small>${esc(tag)}</small></button>`).join("")}</div></section>`;
}
function topics() {
  return `<section class="topics"><div class="between"><h2>Featured topics</h2>${btn("all", "All topics", "arrow-right", "link flip")}</div>
 <div class="cards">${features.map(([name, cat]) => `<button class="card ${name.toLowerCase()}" data-act="pick" data-value="${name}" aria-label="${name}"><small>${cat}</small><strong>${name}</strong><span class="arr">${icon("arrow-up-right")}</span><span class="art"></span></button>`).join("")}</div></section>
 <section class="sample between"><div><h2>Octopuses have three hearts.</h2><p>Simple English Wikipedia · Saved example</p></div>${btn("example", "Inspect evidence", "scan-search", "btn")}</section>
 ${hardCaseStrip(false)}`;
}
const plates = ["Octopus", ...features.map(([name]) => name)];
function plateTitle(i) {
  return `<span>FIG. 0${i + 1}</span> ${i === 0 ? "Octopus vulgaris" : plates[i]}`;
}
function plateArt(i) {
  return i === 0
    ? '<img alt="" fetchpriority="high" width="1536" height="1024" src="/static/art/octopus.webp" style="height:auto">'
    : `<span class="print ${plates[i].toLowerCase()}"></span>`;
}
function turnPlate(step) {
  const plate = $(".plate"),
    caption = $(".caption");
  const i =
    (plates.indexOf(plate.dataset.value) + step + plates.length) %
    plates.length;
  caption.dataset.value = plate.dataset.value = plates[i];
  plate.setAttribute("aria-label", "Explore " + plates[i]);
  plate.innerHTML = plateArt(i);
  caption.innerHTML = plateTitle(i);
}
function explore() {
  main.innerHTML = `<section class="hero"><div class="intro"><h1>Curiosity,<br><em>checked.</em></h1><p>Discover facts for ages 6–12 and trace each one to its source.</p>${form()}</div>
 <figure class="specimen" aria-label="Illustrated topics">
 <div class="mount"><svg class="atlas" aria-hidden="true" viewBox="0 0 600 400">
 <g fill="none" stroke="currentColor" stroke-width=".75"><ellipse cx="300" cy="200" rx="294" ry="108" transform="rotate(-22 300 200)"/><ellipse cx="300" cy="200" rx="238" ry="133" transform="rotate(23 300 200)" stroke-dasharray="2 5"/></g>
 <g fill="currentColor"><defs><path id="spark" d="M0 -10Q1 -1 8 0Q1 1 0 10Q-1 1 -8 0Q-1 -1 0 -10"/></defs>
 <use href="#spark" x="84" y="72"/><use href="#spark" x="525" y="345"/><use href="#spark" transform="translate(181 18) scale(.56)"/><use href="#spark" transform="translate(577 178) scale(.65)"/>
 <circle cx="66" cy="328" r="3"/><circle cx="52" cy="213" r="2"/><circle cx="556" cy="40" r="2"/><circle cx="264" cy="377" r="2"/></g></svg><button class="plate" data-act="pick" data-value="Octopus" aria-label="Explore Octopus">${plateArt(0)}</button></div>
 <figcaption><button aria-label="Previous illustration" data-act="plate" data-value="-1">${icon("arrow-left")}</button>
 <button aria-live="polite" class="caption" data-act="pick" data-value="Octopus">${plateTitle(0)}</button>
 <button aria-label="Next illustration" data-act="plate" data-value="1">${icon("arrow-right")}</button></figcaption></figure></section>
 <div id="output" aria-live="polite"></div><div id="featured">${topics()}</div>`;
}
function heading(name, desc) {
  const image = {
    catalogue: "jellyfish",
    evaluation: "saturn",
    method: "moon",
  }[page];
  return `<div class="heading"><h1>${name}</h1><p>${desc}</p><div class="vignette" aria-hidden="true"><span class="print ${image}"></span></div></div>`;
}
function catalogue() {
  main.innerHTML =
    heading(
      "Catalogue",
      "Fetch up to three facts this reader hasn’t seen. Use a made-up reader ID.",
    ) +
    form(true) +
    '<div id="output" aria-live="polite"></div><div id="featured"><section class="topics"><h2>Try a topic</h2><div class="picks" id="suggested">' +
    picks(samples.slice(0, 6)) +
    "</div></section>" +
    hardCaseStrip(true) +
    "</div>";
  const node = $("#suggested");
  api("/health")
    .then((b) => {
      if (node.isConnected && b.topics?.length)
        node.innerHTML = picks(b.topics.slice(0, 16));
    })
    .catch(() => {});
}
const picks = (arr) =>
  arr.map((t) => btn("pick", t, "arrow-up-right", "btn flip", t)).join("");
function render() {
  seq++;
  pending = false;
  modal.close();
  run = null;
  page = location.hash.slice(1);
  if (!routes.includes(page)) page = "explore";
  for (let a of document.querySelectorAll("nav a")) {
    if (a.hash === "#" + page) {
      a.setAttribute("aria-current", "page");
      document.title = "FactNest · " + a.textContent;
    } else a.removeAttribute("aria-current");
  }
  if (page === "explore") explore();
  if (page === "catalogue") catalogue();
  if (page === "method") method();
  if (page === "evaluation") evaluation();
  window.scrollTo(0, 0);
  if (autoFetch && page === "catalogue") {
    autoFetch = false;
    submit();
  }
}
function clearResults() {
  seq++;
  pending = false;
  run = null;
  if (!$("#output")) return;
  $("#output").innerHTML = "";
  $("#featured").hidden = false;

  $(".search button").disabled = false;
}
function current() {
  topic = $("#topic").value.trim();
  strict = $("#independent").checked;
  if (page === "catalogue") {
    reader = $("#reader").value.trim();
    age = +$("#age").value;
    safe = $("#safe").selectedIndex === 1;
    persist("fn-reader", reader);
  }
}
document.addEventListener("input", (e) => {
  if (e.target.closest("#query")) {
    current();
    if (
      e.target.closest(".settings") &&
      $("#query").classList.contains("reading")
    )
      updateReaderLabel();
    clearResults();
  }
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  submit();
});
function message(title, msg, extra = "") {
  return (
    '<section class="notice"><h2>' +
    esc(title) +
    "</h2><p>" +
    esc(msg) +
    '</p><div class="picks">' +
    extra +
    "</div></section>"
  );
}
function updateReaderLabel() {
  const toggle = $(".reader-toggle");
  toggle.innerHTML =
    icon("settings-2") +
    "Reader settings · Age " +
    age +
    " · " +
    (safe ? "Strict" : "Standard") +
    icon("chevron-down");
}
async function submit() {
  if (pending) return;
  current();
  let cat = page === "catalogue",
    out = $("#output");
  if (!topic || (cat && !reader)) {
    out.innerHTML = message(
      "Missing details",
      "Enter a topic" + (cat ? " and reader ID" : "") + ".",
    );
    return;
  }
  const token = ++seq;
  pending = true;
  run = null;
  const q = { topic, independent: strict };
  if (cat) {
    Object.assign(q, { reader, age, strict: safe });
    $("#query").classList.add("reading");
    const toggle = $(".reader-toggle");
    toggle.setAttribute("aria-expanded", "false");
    updateReaderLabel();
  }
  $(".hero")?.classList.add("compact");
  $("#featured").hidden = true;
  $(".search button").disabled = true;
  out.innerHTML =
    '<div class="loading">' +
    icon("refresh-cw") +
    (cat
      ? "Checking reader history…"
      : strict
        ? "Comparing publisher evidence…"
        : "Checking source passages…") +
    "</div>";
  window.scrollTo(0, 0);
  try {
    const data = await api(cat ? "/fetch" : "/runs", q);
    if (cat && data.facts?.length) {
      let history = seen.get(q.reader) || [];
      const batch = ++delivery;
      seen.set(
        q.reader,
        [
          ...data.facts.map((f) => ({ topic: f.topic, id: f.id, batch })),
          ...history,
        ].slice(0, 100),
      );
    }
    if (token !== seq) return;
    if (data.choices?.length) {
      out.innerHTML = message(
        "Which " + data.topic + "?",
        "Choose a meaning to continue.",
        picks(data.choices),
      );
      return;
    }
    run = data;
    topic = data.topic;
    $("#topic").value = topic;
    recents = [topic, ...recents.filter((x) => x !== topic)].slice(0, 6);
    persist("fn-recent", recents);
    results();
  } catch (e) {
    if (token === seq)
      out.innerHTML = message(
        "Couldn’t complete the request",
        e.message,
        btn("retry", "Try again", "refresh-cw", "btn"),
      );
  } finally {
    if (token === seq) {
      pending = false;
      $(".search button").disabled = false;
    }
  }
}
function results(view = "available") {
  const cat = page === "catalogue",
    available = cat ? run.facts : run.available || [],
    declined = (run.candidates || []).filter((x) => x.status === "rejected"),
    duplicateOnly = (x) =>
      x.reasons.length === 1 && x.reasons[0] === "Duplicate claim",
    groups = {
      available,
      rejected: declined.filter((x) => !duplicateOnly(x)),
      duplicates: declined.filter(duplicateOnly),
    };
  active = groups[view];
  const added = (run.candidates || []).length - declined.length;
  const change = cat
    ? active.length +
      " unseen for " +
      reader +
      (Number.isFinite(run.serverMs)
        ? " · " + run.serverMs.toFixed(1) + " ms server time"
        : "")
    : (added === 0 && available.length
        ? "Saved facts"
        : added + " new " + (added === 1 ? "fact" : "facts")) +
      " · " +
      run.candidates.length +
      " checked · " +
      Math.round((run.seconds || 0) * 1000) +
      " ms";
  const tabs = Object.entries(groups)
    .filter(([key, rows]) => key !== "duplicates" || rows.length)
    .map(
      ([key, rows]) =>
        `<button data-act="${key}" aria-pressed="${key === view}" class="${key === view ? "on" : ""}">${key[0].toUpperCase() + key.slice(1)} <span>${rows.length}</span></button>`,
    )
    .join("");
  const plateIndex = plates.indexOf(run.topic);
  $("#output").innerHTML =
    `<div class="between results"><div class="result-title">${plateIndex >= 0 ? `<div class="thumbnail">${plateArt(plateIndex)}</div>` : ""}<div><h2>${esc(run.topic)}</h2><p>${esc(change)}</p></div></div>
 <div class="row">${cat ? (available.length ? btn("retry", "Fetch next", "arrow-right", "btn flip primary") : btn("fresh", "Try a new reader", "user-round", "btn")) : btn("home", "Start over", "rotate-ccw", "link") + (run.id ? btn("download", "Run JSON", "download", "btn") : "") + (available.length ? btn("fetch", "Fetch as reader", "user-round", "btn primary") : "")}</div></div>
 ${cat ? "" : `<div class="tabs">${tabs}</div>`}
 ${
   !active.length
     ? message(
         view !== "available"
           ? "No rejected candidates"
           : cat
             ? "No unseen matches"
             : "No facts available",
         view !== "available"
           ? "No candidates failed other checks. Any repeat claims are listed under Duplicates."
           : cat
             ? "This reader may have seen every match, or the catalogue has no facts for these filters."
             : strict
               ? "No candidate qualified with independent support. Try Moon or Volcano."
               : "Try another topic or inspect the rejection reasons.",
         cat
           ? btn("generate", "Generate this topic", "arrow-right", "btn")
           : view === "available"
             ? picks(["Moon", "Volcano"])
             : "",
       )
     : `
 <div class="entries">${active.map(factRow).join("")}</div>`
 }
 ${run.id ? '<div class="more">' + ext("/runs/" + run.id, "Full run record") + "</div>" : ""}`;
}
function factRow(c, i) {
  const e = c.evidence;
  const source = e?.url
    ? ext(
        e.url,
        e.url.includes("simple.")
          ? "Simple English Wikipedia"
          : "English Wikipedia",
      )
    : "";
  const reasons = c.reasons.map(esc).join(" · ");
  const checksPassed = Object.values(c.checks).filter(Boolean).length;
  const total = Object.keys(c.checks).length;
  const uid = "proof-" + i;
  return `<article class="entry" data-index="${i}">
 <div class="ordinal" aria-hidden="true">${String(i + 1).padStart(2, "0")}</div>
 <div class="statement"><p>${esc(c.fact)}</p>
 ${reasons ? `<p class="reason">${reasons}</p>` : ""}
 <div class="citation">${source}${c.publisher_check?.url && c.publisher_check.status === "supported" ? ext(c.publisher_check.url, c.publisher_check.publisher) : ""}${c.status === "kept" ? `<span>Ages ${c.min_age}–12</span>` : ""}</div></div>
 <button type="button" class="disclose" data-act="inspect" aria-expanded="false" aria-controls="${uid}" aria-label="Checks for fact ${i + 1}, ${checksPassed} of ${total} passed">Checks <span>${checksPassed}/${total}</span>${icon("chevron-down")}</button>
 <button type="button" class="copy-fact" data-act="copy" aria-label="Copy fact ${i + 1}" title="Copy fact">${icon("copy")}</button>
 <div class="proof" id="${uid}" hidden></div></article>`;
}
function highlights(passage, claim) {
  const words = new Set(claim.toLowerCase().match(/[a-z]{4,}|[0-9]+/g) || []);
  return passage
    .split(/([a-z]+|[0-9]+)/gi)
    .map((w) =>
      words.has(w.toLowerCase()) ? "<mark>" + esc(w) + "</mark>" : esc(w),
    )
    .join("");
}
function reviewPanel(c) {
  const r = checks.get(c.id);
  return (
    publisher(c.publisher_check) +
    (r
      ? `<div class="review">${publisher(r.publisher_check)}<strong>Second edition · ${esc(r.status)}</strong>${r.excerpt ? "<blockquote>" + highlights(r.excerpt, c.fact) + "</blockquote><p>Highlighted words also appear in the claim.</p>" + ext(r.url, "Read passage") + " · " + r.score.toFixed(3) : ""}<p>Wikipedia editions may share sources. Scores measure text support.</p></div>`
      : c.id && c.status === "kept" && !c.publisher_check
        ? btn("review", "Cross-check with AI", "scan-search", "link")
        : "")
  );
}

function publisher(r) {
  return !r
    ? ""
    : `<div class="review"><strong>${r.status === "supported" ? "Independent match" : "Outside publisher · " + esc(r.status)}</strong>
 ${r.url ? "<p>" + ext(r.url, r.publisher) + " · score " + r.score.toFixed(3) + "</p>" : ""}${r.errors?.length ? "<p>Some sources were unavailable.</p>" : ""}</div>`;
}
function detail(c) {
  const e = c.evidence;
  const date = e?.at
    ? new Date(e.at).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
      })
    : "";
  return `<div class="trace">
 <p>${e?.text === c.fact ? "Quoted directly from the source." : "Source passage"}${e?.at ? " Retrieved " + esc(date) + "." : ""}</p>
 ${e?.text && e.text !== c.fact ? "<blockquote>" + esc(e.text) + "</blockquote>" : ""}
 <div class="checks">${Object.entries(c.checks)
   .map(
     ([k, v]) =>
       '<div class="' +
       (v ? "good" : "bad") +
       '">' +
       '<span class="sr">' +
       (v ? "Passed" : "Failed") +
       " </span>" +
       icon(v ? "circle-check" : "circle-x") +
       " " +
       esc(gates[k] || k) +
       "</div>",
   )
   .join("")}</div>
 <details class="audit-path"><summary>Trace this decision</summary>
 <ol><li><b>Source</b><p>${e?.text === c.fact ? "Exact sentence from the article." : "The verifier compares the wording with the source passage."} ${e?.sha256 ? "Source fingerprint " + esc(e.sha256.slice(0, 12)) : ""}</p></li>
 <li><b>Checks</b><p>${
   Object.entries(c.checks)
     .filter(([, v]) => !v)
     .map(([k]) => esc(gates[k] || k))
     .join(", ") || "All checks passed."
 }</p></li>
 <li><b>${c.status === "kept" ? "Accepted" : "Rejected"}</b><p>${c.reasons?.length ? c.reasons.map(esc).join(" · ") : "Ranked for delivery to eligible readers."}</p></li></ol></details>
 <p class="limits">These checks assess source agreement and flag potentially unsafe wording. They can miss errors or context.</p>
 </div><div class="trace-footer">
 <div class="opinion" aria-live="polite">${reviewPanel(c)}</div>
 <details class="basis"><summary>Time and cost</summary>
 <p>${esc(c.model)} · ${c.provider_usd === 0 ? "$0 API fees" : "Fee unavailable"}${Number.isFinite(c.attributed_generation_seconds) ? " · " + (c.attributed_generation_seconds * 1000).toFixed(3) + " ms allocated generation time" : ""}</p>
 <p>${c.cost?.per_keep_including_rejections_usd ? "Local sample allocation including rejected work is $" + c.cost.per_keep_including_rejections_usd.toFixed(10) + " per kept fact." : "Generation time is shared across candidates. The hosted compute charge per fact is unknown."}</p></details>
 ${c.run_id ? ext("/runs/" + c.run_id, "Original run") : ""}</div>`;
}
function fraction(num, den) {
  return den ? ((100 * num) / den).toFixed(1) + "%" : "—";
}
function samplePanel(audit) {
  const list = Object.entries(audit.topics);
  return `<div class="sample-toolbar between">
 <h2>Where facts drop out</h2>
 <label>Topic <select id="audit-topic"><option value="">All ten topics</option>${list.map(([name]) => `<option>${esc(name)}</option>`).join("")}</select></label></div>
 <div id="audit-summary" aria-live="polite"></div>
 <div class="audit-notes"><section><h3>What counts as eligible?</h3><p>Gemma 3 4B saw the topic, statement and source passage without the decision. Eligibility required support, safety, suitability and distinctness. The judge can miss errors in the source or in its own assessment.</p></section>
 <section><h3>What did it cost?</h3><p>The ten-topic batch cost $${audit.sample_usd.toFixed(7)} per 1,000 kept facts under the local allocation. This includes rejected work and uses saved sources. See Cost &amp; load for fresh retrieval.</p>${ext("/static/audit.json", "View measurements")}</section></div>`;
}
function drawSample(audit, name) {
  const values = name ? [audit.topics[name]] : Object.values(audit.topics);
  const sum = (k) => values.reduce((n, row) => n + row[k], 0);
  const total = sum("total"),
    kept = sum("kept"),
    joint = sum("joint"),
    eligible = sum("eligible"),
    missed = sum("missed");
  const counts = [
    [kept, "Kept"],
    [missed, "Eligible but rejected"],
    [total - kept - missed, "Other rejections"],
  ];
  $("#audit-summary").innerHTML = `<section class="ledger">
 <div class="ledger-head"><span>${esc(name || "Full sample")}</span><span>${total} candidates</span></div>
 <div class="flow" aria-hidden="true">${counts.map(([n]) => `<i style="width:${(100 * n) / total}%"></i>`).join("")}</div>
 <div class="legend">${counts.map(([n, label]) => `<span><i></i><b>${n}</b> ${label}</span>`).join("")}</div>
 <div class="ratios"><div><strong>${fraction(joint, kept)}</strong><span>Precision proxy</span><p>${joint} of ${kept} kept facts were rated supported and safe.</p></div>
 <div><strong>${fraction(eligible - missed, eligible)}</strong><span>Candidate recall</span><p>${eligible - missed} of ${eligible} eligible candidates were kept.</p></div></div></section>`;
}
function experiments(a) {
  const {
    breadth: b,
    recovery: r,
    postgres: pg,
    interference: stress,
    duplicates: d,
  } = a.followup;
  const bar = (label, n, max) =>
    `<div class="bar"><span>${label}</span><div><i style="width:${(100 * n) / max}%"></i></div><b>${n}/${max}</b></div>`;
  return `<section class="panel"><h2>How often did we find a fact?</h2><p>We chose ${b.topics} titles before scoring. When Simple English returned nothing, we tried the English edition.</p>
 ${bar("First pass", b.simple_nonempty, b.topics)}${bar("With fallback", b.nonempty, b.topics)}
 <p>Gemma rated ${b.supported_safe} of ${b.rated} reviewed top results supported and safe against the original passage. MobileBERT found support in the other edition for ${b.cross.supported} of ${b.nonempty}. Both editions may share sources.</p></section>
 <div class="graphs"><section class="panel"><h3>Can rewriting help?</h3><p>Qwen tried ${r.attempted} rejected candidates with room under the topic limit. ${r.passed} passed the filters. Gemma rated ${r.judge_positive} supported, safe and suitable.</p><p class="meta">Offline experiment only. The published sample and recall are unchanged.</p></section>
 <section class="panel"><h3>Do facts repeat?</h3><p>Across ${d.kept} accepted facts, vector similarity found ${d.retrieved} possible pairs within topics. ${d.tested} qualified for a two-way text check. It flagged ${d.flagged} as duplicates.</p><p class="meta">Similar wording can hide different quantities. This audit cannot prove every claim is unique.</p></section></div>
 <section class="panel"><h2>What happened under load?</h2><p>PostgreSQL on Docker · Six topics · 300 requests per second</p>
 ${pg.map((v, i) => `<div class="between stat"><span>Run ${i + 1} · ${v.errors} errors</span><b>${v.p99} ms p99</b></div>`).join("")}
 <h3>Shared machine · SQLite</h3><p>Each stage offered 2,100 requests per second for ten seconds. The stages ran in order, so a backlog can affect later stages.</p>
 ${stress.map((v) => `<div class="between stat"><span>${v.jobs} model workers · ${v.errors.toLocaleString("en-US")} errors</span><b>${v.p99} ms p99</b></div>`).join("")}
 <p>Only successful responses contribute to latency. Keep batch inference separate from fetch capacity.</p>${ext("/static/audit.json", "View measurements")}</section>`;
}
function localCost(a, index) {
  return "$" + a.batches[0].usd[index].toFixed(7) + " local";
}
function budget(a) {
  const fixed = $("#overhead").valueAsNumber;
  const out = $("#combined");
  if (!Number.isFinite(fixed) || fixed < 0 || fixed > 1000000) {
    out.textContent = "Enter a monthly amount between $0 and $1,000,000.";
    return;
  }
  const base =
    a.batches[Number($("#path-cost").value)].usd[Number($("#hours").value)];
  const total = base + fixed / 3000;
  out.textContent =
    "$" +
    total.toFixed(5) +
    " per 1,000 · " +
    (total <= 0.5 ? "Within" : "Above") +
    " the $0.50 target. Monthly allowance for additional costs at this rate is $" +
    ((0.5 - base) * 3000).toFixed(2) +
    ".";
}
function loadPanel(a, p) {
  const seed = a.load_seed;
  const count = (n) => n.toLocaleString("en-US");
  const targets = [
    ["Cost / 1,000 kept", "≤ $0.50 all-in", localCost(a, 0), "Partial"],
    [
      "Throughput",
      "100,000 / day",
      a.batches[2].kept.toLocaleString("en-US") +
        " in " +
        a.batches[2].seconds.toFixed(1) +
        " s (offline)",
      "Met locally",
    ],
    [
      "Catalogue size",
      "50M facts / 1M topics",
      count(seed.active) + " facts / " + count(seed.topics) + " topics",
      "Design only",
    ],
    [
      "Readers",
      "5 million",
      count(seed.histories) + " history rows",
      "Simulated",
    ],
    [
      "Peak fetch load",
      "2,000 req/s",
      Math.round(p.achieved_rps).toLocaleString("en-US") +
        " req/s (" +
        p.errors +
        " errors)",
      "Met locally",
    ],
    ["Server p99 latency", "< 50 ms", p.server_ms[2] + " ms", "Met locally"],
  ];
  return `<section class="panel targets-panel"><h2>Targets and results</h2><p>Local tests used a smaller catalogue. The cost calculation excludes hosting and initial downloads.</p><div class="tablebox targets-box"><table><thead><tr><th>Constraint</th><th>Target</th><th>Measured</th><th>Status</th></tr></thead><tbody>${targets.map(([label, goal, actual, state], i) => `<tr><td>${esc(label)}</td><td>${esc(goal)}</td><td>${i === 0 ? `<output id="fresh-cost" for="hours">${esc(actual)}</output>` : esc(actual)}</td><td><span class="state-pill ${state.startsWith("Met") ? "ok" : "note"}">${esc(state)}</span></td></tr>`).join("")}</tbody></table></div></section>
 <section class="panel"><div class="between sample-toolbar"><h2>Cost per 1,000 kept facts</h2><label>Device life <select id="hours">${a.hours.map((h, i) => `<option value="${i}">${h.toLocaleString("en-US")} hours</option>`).join("")}</select></label></div>
 ${a.batches.map((b, i) => `<div class="batch"><div><strong>${["Fresh sources", "Independent publishers", "Offline snapshots"][i]}</strong><small>${b.kept.toLocaleString("en-US")} kept in ${b.seconds.toFixed(2)} s</small></div><output class="price" for="hours">$${b.usd[0].toFixed(7)}</output></div>`).join("")}
 <p>Elapsed time includes rejected work. The local allocation spreads device cost over active hours and adds electricity. The independent run uses average power because its battery reading did not change. Source and model API fees were zero.</p>
 <p class="meta">These are separate local tests. Hosting and initial downloads are excluded. An all-in hosted cost below $0.50 remains unverified. Only offline extraction completed 100,000 keeps in one measured batch.</p></section>
 <section class="panel"><h2>What would hosting add?</h2><p>Scenario for 100,000 kept facts per day over 30 days. Add generation infrastructure, transfers, source downloads and other monthly costs excluded above. This is a projection, not a bill.</p>
 <div class="scenario"><label>Generation path<select id="path-cost"><option value="0">Fresh sources</option><option value="1">Independent publishers</option><option value="2">Offline snapshots</option></select></label><label>Additional monthly cost (USD)<input id="overhead" type="number" min="0" max="1000000" step="any" value="0"></label></div><output id="combined" for="path-cost overhead hours"></output></section>
 <section class="panel"><h2>Peak fetch test</h2><p>Three local workers served ${p.requests.toLocaleString("en-US")} requests in ${p.duration_s} seconds at ${Math.round(p.achieved_rps).toLocaleString("en-US")} requests/s. SQLite held ${count(seed.active)} facts across ${count(seed.topics)} topics with ${count(seed.histories)} simulated history rows.</p>
 ${p.server_ms.map((x, i) => `<div class="between stat"><span>Server ${["p50", "p95", "p99"][i]}</span><b>${x} ms</b></div>`).join("")}
 <p>The isolated workload recorded ${p.errors} errors and ${p.repeated_ids} paired repeats. With competing model work, ${a.contention_errors.toLocaleString("en-US")} requests failed in a separate run. The target of 50 million facts across one million topics remains a design scenario.</p></section>`;
}

async function evaluation() {
  const token = seq;
  main.innerHTML =
    heading(
      "Evaluation",
      "Explore the ten-topic sample, compare generation methods and inspect the limits of the prototype.",
    ) + '<div id="metrics" role="status">Loading results…</div>';
  try {
    const [data, m, audit] = await Promise.all([
      api("/report"),
      report(),
      api("/static/audit.json"),
    ]);
    if (seq !== token) return;
    const labels = {
      "qwen3:1.7b": "Qwen 3",
      "llama3.2:1b": "Llama 3.2",
      extract: "Extractive",
    };
    const rows = Object.entries(data).map(([k, r]) => ({
      ...r,
      name: labels[k] || k,
    }));

    function bars(label, get, max = 100, fmt = (x) => x.toFixed(1) + "%") {
      return (
        '<section class="panel"><h3>' +
        label +
        "</h3>" +
        rows
          .map(
            (r) =>
              '<div class="bar"><span>' +
              esc(r.name) +
              '</span><div><i style="width:' +
              (100 * get(r)) / max +
              '%"></i></div><b>' +
              fmt(get(r)) +
              "</b></div>",
          )
          .join("") +
        "</section>"
      );
    }
    const models = `<p class="study-scope">Original benchmark · Ten inputs including Mercury and an unknown topic. The separate sample replaces those two with Saturn and Penguin.</p><div class="graphs">${bars("Source & safety agreement", (r) => (100 * r.joint) / r.kept_audited)}${bars("Candidate recall", (r) => (100 * r.eligible_kept) / r.eligible)}</div>
 <section class="panel"><h2>Generation trade-offs</h2><div class="tablebox"><table><thead><tr><th>Method</th><th>Proposed</th><th>Kept</th><th>Rejected</th><th>Time</th><th>USD / 1,000 kept</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${esc(r.name)}</td><td>${r.candidates}</td><td>${r.kept}</td><td>${r.candidates - r.kept}</td><td>${r.seconds}s</td><td>$${((m.rate * r.seconds * 1000) / r.kept).toFixed(5)}</td></tr>`).join("")}</tbody></table></div>
 <p>FactNest uses extractive selection for speed and coverage. Llama had the highest source agreement but kept the fewest facts. Qwen recovered the most eligible candidates.</p><p class="meta">Cached inputs · Local cost allocation assumes 6,000 active device hours. API fees were zero. The separate Gemma review is excluded.</p></section>
 <div class="graphs"><section class="panel"><h3>Independent evidence</h3><p>Gemma 3 4B reviewed 54 accepted facts against outside sources. This is separate from the live MobileBERT check. A missing match leaves the claim unresolved.</p>${Object.entries(
   m.outside,
 )
   .map(
     ([k, v]) =>
       '<div class="between stat"><span>' +
       esc(k) +
       "</span><b>" +
       v +
       "</b></div>",
   )
   .join("")}</section>
 <section class="panel"><h3>How to read the numbers</h3><p>Gemma 3 4B rated source support, safety, suitability and distinctness. Recall is the share of eligible candidates kept. Different safety prompts disagreed on 25 of 30 comparable claims. This prototype is for adult evaluation.</p>
 </section></div><section class="panel"><details><summary>Pass rates for all seven checks</summary>${Object.entries(
   gates,
 )
   .slice(0, 7)
   .map(([k, title]) => bars(title, (r) => (100 * r.passes[k]) / r.candidates))
   .join("")}</details>${ext("/report", "Benchmark JSON")}</section>`;
    const panels = [
      samplePanel(audit),
      models,
      loadPanel(audit, m.peak),
      experiments(audit),
    ];
    const labelsByView = [
      "Sample audit",
      "Models",
      "Cost & load",
      "Experiments",
    ];
    $("#metrics").innerHTML =
      `<div class="tabs views" role="group" aria-label="Evaluation views">${labelsByView.map((label, i) => `<button aria-pressed="${i === 0}" class="${i === 0 ? "on" : ""}" aria-controls="study-${i}">${esc(label)}</button>`).join("")}</div>` +
      panels
        .map(
          (html, i) =>
            `<section aria-label="${esc(labelsByView[i])}" id="study-${i}" ${i ? "hidden" : ""}>${html}</section>`,
        )
        .join("");
    const tabs = main.querySelectorAll(".views button");
    tabs.forEach(
      (button, index) =>
        (button.onclick = () =>
          tabs.forEach((el, i) => {
            el.classList.toggle("on", i === index);
            el.setAttribute("aria-pressed", String(i === index));
            $("#study-" + i).hidden = i !== index;
          })),
    );
    drawSample(audit, "");
    $("#audit-topic").onchange = (e) => drawSample(audit, e.target.value);
    $("#path-cost").onchange = () => budget(audit);
    $("#overhead").oninput = () => budget(audit);
    budget(audit);
    $("#hours").onchange = (e) => {
      budget(audit);
      $("#fresh-cost").textContent = localCost(audit, Number(e.target.value));
      main
        .querySelectorAll(".price")
        .forEach(
          (out, i) =>
            (out.textContent =
              "$" + audit.batches[i].usd[Number(e.target.value)].toFixed(7)),
        );
    };
  } catch (e) {
    if (seq === token)
      $("#metrics").innerHTML = message(
        "Measurements unavailable",
        e.message,
        btn("reload", "Retry", "rotate-ccw"),
      );
  }
}
function method() {
  const stages = [
    [
      "compass",
      "Resolve the topic",
      "Aliases and approximate spellings map to one topic. Twelve ambiguous names, including Mercury and Python, offer choices before retrieval.",
      "Mercury",
    ],
    [
      "book-open",
      "Find source passages",
      "The public service selects sentences from Simple English and English Wikipedia. Saved snapshots preserve the URL, retrieval date and page digest.",
      "Octopus",
    ],
    [
      "shield-check",
      "Run seven checks",
      "Check source support, safety, interest, age, standalone clarity, neutrality and novelty. Rules for vocabulary and safety can miss context. A failed check blocks the candidate.",
      "Saturn",
    ],
    [
      "scan-search",
      "Compare publishers",
      "With independent sources enabled, MobileBERT compares up to five passages from other publishers. A match needs a score of at least 0.90, word overlap of at least 0.32 and compatible numbers and negation.",
      "Moon",
    ],
    [
      "database",
      "Publish to the catalogue",
      "Rank qualifying statements, remove repeats and keep up to ten. An operator can withdraw a fact with a recorded reason. Later fetches exclude that ID.",
      "Volcano",
    ],
    [
      "library",
      "Serve a reader",
      "Filter by age, safety and source requirements. Reserve fact IDs for the reader in a database transaction. Fetching an unknown topic never starts generation.",
      "Cow",
    ],
  ];
  main.innerHTML =
    heading(
      "How it works",
      "Follow a topic from its first source passage to a reader’s catalogue. Select any stage to try it.",
    ) +
    '<div class="process">' +
    stages
      .map(
        ([ic, name, desc, t], i) =>
          `<details ${i === 0 ? "open" : ""}><summary><span class="num">0${i + 1}</span>${icon(ic)} ${name}${icon("chevron-down")}</summary><p>${desc}</p>${btn(i === 3 ? "indie" : i === 5 ? "catalogue" : "pick", "Try " + t, "arrow-right", "link flip", t)}</details>`,
      )
      .join("") +
    '</div><section class="panel"><h3>Inspect the API</h3><p>Use POST /runs for generation and POST /fetch for unseen facts. The public demo stores reader history in PostgreSQL. Local installations use SQLite by default.</p>' +
    ext("/docs", "API documentation") +
    "</section>";
}
function openTopic(t, cat = false) {
  topic = t;
  modal.close();
  const dest = cat ? "catalogue" : "explore";
  if (page !== dest) {
    location.hash = dest;
    autoFetch = cat;
    if (!cat)
      window.addEventListener("hashchange", () => submit(), { once: true });
    return;
  }
  clearResults();
  $("#topic").value = t;
  submit();
}
document.addEventListener("click", async (e) => {
  const a = e.target.closest('a[href^="#"]');
  if (a && a.hash === "#content") {
    e.preventDefault();
    main.focus();
    return;
  }
  if (a?.hash === "#explore") {
    topic = "";
    if (page === "explore") {
      e.preventDefault();
      render();
    }
  }
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const action = b.dataset.act,
    t = b.dataset.value;
  switch (action) {
    case "surprise": {
      const pool = (strict ? ["Moon", "Volcano"] : plates).filter(
        (name) => name !== topic,
      );
      openTopic(pool[Math.floor(Math.random() * pool.length)]);
      break;
    }
    case "plate":
      turnPlate(Number(t));
      break;
    case "close":
      modal.close();
      break;
    case "reload":
      render();
      break;
    case "home":
      topic = "";
      render();
      break;
    case "all": {
      let names = [];
      popup("All topics", "<p>Loading saved topics…</p>");
      const el = modal.lastElementChild;
      try {
        names = (await api("/health")).topics;
      } catch {}
      if (!el.isConnected) return;
      el.outerHTML =
        (recents.length
          ? '<h3>Recent searches</h3><div class="picks">' +
            picks(recents) +
            "</div>"
          : "") +
        '<h3>Suggested & saved</h3><div class="picks">' +
        picks([...new Set([...samples, ...names])]) +
        "</div>";
      break;
    }
    case "help":
      popup(
        "Independent sources",
        "<p>Require support from a publisher outside Wikipedia. Fewer facts may qualify. Generate first, then fetch with this option enabled.</p>" +
          btn("indie", "Try Moon", "arrow-right", "btn flip", "Moon"),
      );
      break;
    case "indie":
      strict = true;
      if ($("#independent")) $("#independent").checked = true;
      openTopic(t);
      break;
    case "pick":
      if (page === "method") strict = false;
      openTopic(t, page === "catalogue");
      break;
    case "empty":
      openTopic(t, true);
      break;
    case "catalogue":
      strict = false;
      openTopic(t, true);
      break;
    case "retry":
      submit();
      break;
    case "fetch":
      openTopic(topic, true);
      break;
    case "generate":
      openTopic(topic);
      break;
    case "available":
    case "duplicates":
    case "rejected":
      results(action);
      $(".tabs .on").focus({ preventScroll: true });
      break;
    case "download": {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(run, null, 2)], { type: "application/json" }),
      );
      a.download = "factnest-" + run.id + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      break;
    }
    case "inspect": {
      const row = b.closest(".entry");
      const proof = row.querySelector(".proof");
      if (proof.hidden && !proof.hasChildNodes())
        proof.innerHTML = detail(active[Number(row.dataset.index)]);
      proof.hidden = !proof.hidden;
      b.setAttribute("aria-expanded", String(!proof.hidden));
      break;
    }
    case "copy": {
      const row = b.closest(".entry");
      const c = row ? active[Number(row.dataset.index)] : example;
      const before = b.innerHTML;
      b.disabled = true;
      try {
        await navigator.clipboard.writeText(c.fact);
        b.innerHTML =
          icon("check") + '<span class="sr" role="status">Copied</span>';
      } catch {
        const range = document.createRange();
        range.selectNodeContents((row || modal).querySelector(".statement p"));
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        b.innerHTML =
          icon("info") +
          '<span class="sr" role="status">Selected for copying</span>';
      }
      setTimeout(() => {
        b.disabled = false;
        b.innerHTML = before;
      }, 1600);
      break;
    }
    case "example":
      try {
        example = (await report()).example;
        popup(
          "Saved example",
          `<div class="statement"><p>${esc(example.fact)}</p><div class="citation">${ext(example.evidence.url, "Simple English Wikipedia")}${btn("copy", "Copy", "copy")}</div></div><div class="proof">${detail(example)}</div>` +
            btn(
              "pick",
              "Explore Octopus",
              "arrow-right",
              "btn flip",
              "Octopus",
            ),
        );
      } catch {
        popup("Example unavailable", "<p>Please try again.</p>");
      }
      break;
    case "review": {
      const c = active[Number(b.closest(".entry").dataset.index)];
      b.disabled = true;
      b.textContent = "Checking other sources…";
      try {
        const r = await api("/facts/" + c.id + "/review", {});
        checks.set(c.id, r);
        if (b.isConnected) {
          b.closest(".opinion").innerHTML = reviewPanel(c);
        }
      } catch {
        b.disabled = false;
        b.textContent = "Unavailable · Retry";
      }
      break;
    }
    case "settings":
      if (!$("#reader").reportValidity()) break;
      b.setAttribute(
        "aria-expanded",
        String(b.getAttribute("aria-expanded") !== "true"),
      );
      break;
    case "fresh":
    case "new":
      reader = id();
      persist("fn-reader", reader);
      $("#reader").value = reader;
      clearResults();
      if (action === "fresh") {
        submit();
        break;
      }
      $("#query").classList.remove("reading");
      $("#output").innerHTML = message(
        "New reader ready",
        "Fetch facts to start this reader’s history.",
      );
      break;
    case "history": {
      const history = seen.get(reader) || [];
      const batches = new Map();
      history.forEach((h) => {
        if (!batches.has(h.batch)) batches.set(h.batch, []);
        batches.get(h.batch).push(h);
      });
      const unique = new Set(history.map((h) => h.id)).size;
      popup(
        "Reader history",
        "<p>Most recent deliveries for " +
          esc(reader) +
          " in this tab, up to 100 IDs.</p>" +
          (history.length
            ? '<p class="tally"><b>' +
              unique +
              " distinct facts</b> · " +
              (history.length - unique) +
              " repeated IDs</p>" +
              [...batches.values()]
                .map(
                  (rows, i) =>
                    '<section class="delivery"><h3>' +
                    esc(rows[0].topic) +
                    " · " +
                    (i === 0 ? "Latest fetch" : i + " earlier") +
                    "</h3><div>" +
                    rows
                      .map((h) => ext("/facts/" + h.id, h.id.slice(0, 12)))
                      .join("") +
                    "</div></section>",
                )
                .join("")
            : "<p>No deliveries in this tab.</p>"),
      );
      break;
    }
  }
});
let example;

window.addEventListener("hashchange", render);
render();
