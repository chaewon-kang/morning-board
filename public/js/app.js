// Loading, rendering and event wiring for the Morning Board page.
// Every piece of fetched text goes in with textContent; links only through safeUrl.
import {
  selectCards, rankCards, hiddenCount, descriptionOnlyCount, ageLabel, safeUrl, loadPrefs, savePrefs,
  badges, payLine, visaLines, regionTag, kstStamp, sourceState, sourceName, boardRows, boardLinks, employerLabel, groupEmployers, employerSummary, staleNotice,
} from "./logic.js";

const THEME_KEY = "morning-board:theme"; // also read by theme.js before first paint
const $ = (id) => document.getElementById(id);

function storage() {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

// el("p", { className: "x" }, "text", childNode) — strings become text nodes, never markup.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "className") node.className = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child === null || child === undefined || child === "") continue;
    node.append(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return node;
}

function link(text, url) {
  const href = safeUrl(url);
  if (!href) return el("span", {}, text);
  return el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
}

const text = (v) => (typeof v === "string" ? v : "");

// ------------------------------------------------------------------ theme

function systemDark() {
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
}

function currentTheme() {
  const set = document.documentElement.dataset.theme;
  if (set === "light" || set === "dark") return set;
  return systemDark() ? "dark" : "light";
}

function showThemeButton() {
  const other = currentTheme() === "dark" ? "light" : "dark";
  const button = $("theme");
  button.textContent = other;
  button.setAttribute("aria-label", `Switch to the ${other} theme`);
}

// theme.js has already applied any remembered theme; this only keeps the toggle.
function setupTheme() {
  showThemeButton();
  $("theme").addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      storage()?.setItem(THEME_KEY, next);
    } catch {
      // Remembering is a courtesy, not a requirement.
    }
    showThemeButton();
  });
  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", showThemeButton);
  }
}

// ------------------------------------------------------------------ state

const state = {
  items: [],
  prefs: null,
  fieldNames: new Map(),
  expanded: false,
  now: new Date().toISOString(),
};

function update(change) {
  state.prefs = { ...state.prefs, ...change };
  state.expanded = false;
  savePrefs(storage(), state.prefs);
  render();
}

function toggleIn(list, value) {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

// ------------------------------------------------------------------ controls

function buildFieldChips() {
  const box = $("fields");
  box.replaceChildren();
  for (const [slug, name] of state.fieldNames) {
    const chip = el("button", { type: "button", className: "chip", "data-field": slug, "aria-pressed": "false" }, name);
    chip.addEventListener("click", () => update({ fields: toggleIn(state.prefs.fields, slug) }));
    box.append(chip);
  }
}

function wireStaticControls() {
  for (const chip of $("places").querySelectorAll("[data-region]")) {
    chip.addEventListener("click", () => update({ regions: toggleIn(state.prefs.regions, chip.dataset.region) }));
  }
  for (const chip of $("filters").querySelectorAll("[data-pref]")) {
    chip.addEventListener("click", () => update({ [chip.dataset.pref]: !state.prefs[chip.dataset.pref] }));
  }
  $("more").addEventListener("click", () => {
    state.expanded = true;
    render();
    $("cards").children[10]?.querySelector("a")?.focus();
  });
  $("place-toggle").addEventListener("click", () => update({ showOther: !state.prefs.showOther }));
  $("desc-toggle").addEventListener("click", () => update({ titleOnly: false }));
}

function showPressed() {
  const { prefs } = state;
  for (const chip of $("fields").querySelectorAll("[data-field]")) {
    chip.setAttribute("aria-pressed", String(prefs.fields.includes(chip.dataset.field)));
  }
  for (const chip of $("places").querySelectorAll("[data-region]")) {
    chip.setAttribute("aria-pressed", String(prefs.regions.includes(chip.dataset.region)));
  }
  for (const chip of $("filters").querySelectorAll("[data-pref]")) {
    chip.setAttribute("aria-pressed", String(Boolean(prefs[chip.dataset.pref])));
  }
}

// ------------------------------------------------------------------ cards

function cardNode(card) {
  const title = el("h3", { className: "card-title" }, link(text(card.title), card.url));

  const where = el("p", { className: "card-where" },
    el("span", { className: text(card.org) ? "card-org" : "card-org card-org-missing" }, employerLabel(card)),
    text(card.location_raw) ? el("span", { className: "card-place" }, text(card.location_raw)) : null,
    el("span", { className: "region-tag" }, regionTag(card)),
  );

  const badgeLine = el("p", { className: "badges" });
  for (const b of badges(card)) badgeLine.append(el("span", { className: "badge" }, b.text));

  // The posting's own words about pay and visas, set as text and never judged.
  const pay = payLine(card);
  const said = [
    pay ? el("p", { className: "said said-quote" }, pay) : null,
    ...visaLines(card).map((line) => el("p", { className: line.quoted ? "said said-quote" : "said" }, line.text)),
  ];

  const matched = el("p", { className: "matched" });
  if (card.why.length) matched.append(el("span", { className: "why" }, `matched: ${card.why.join(", ")}`));
  for (const slug of card.fieldTags) {
    matched.append(el("span", { className: "field-tag" }, state.fieldNames.get(slug) || slug));
  }
  const age = ageLabel(card.posted_at, state.now) || ageLabel(card.first_seen, state.now);
  if (age) matched.append(el("span", { className: "age" }, age));
  matched.append(el("span", { className: "score", title: "score" }, String(card.score)));

  return el("li", { className: "card" }, title, where, badgeLine, ...said, matched);
}

function render() {
  showPressed();
  const { items, prefs } = state;
  const cards = selectCards(items, prefs);
  const top = rankCards(cards, 10);
  const shownIds = new Set(top.map((c) => c.id));
  const rest = cards.filter((c) => !shownIds.has(c.id));
  const list = state.expanded ? [...top, ...rest] : top;

  $("cards").replaceChildren(...list.map(cardNode));

  const status = $("status");
  if (!cards.length) {
    status.textContent = prefs.fields.length
      ? "No jobs match your current filters. Try turning off a filter or adding a field or place."
      : "No field is chosen. Pick one or more fields above.";
    status.hidden = false;
  } else {
    status.textContent = "";
    status.hidden = true;
  }

  const more = $("more");
  more.hidden = state.expanded || rest.length === 0;
  more.textContent = `Show more (${rest.length})`;

  const hidden = hiddenCount(items, prefs);
  const wouldHide = prefs.showOther ? hiddenCount(items, { ...prefs, showOther: false }) : 0;
  const note = $("place-note");
  if (hidden > 0) {
    $("place-note-text").textContent = `${hidden} hidden outside your places ·`;
    $("place-toggle").textContent = "show";
    note.hidden = false;
  } else if (wouldHide > 0) {
    $("place-note-text").textContent = `Showing ${wouldHide} outside your places ·`;
    $("place-toggle").textContent = "hide";
    note.hidden = false;
  } else {
    note.hidden = true;
  }

  const descOnly = descriptionOnlyCount(items, prefs);
  $("desc-note-text").textContent = `${descOnly} more match only in the description ·`;
  $("desc-note").hidden = descOnly === 0;
}

// ------------------------------------------------------------------ footer

function renderSources(meta) {
  const list = $("sources");
  list.replaceChildren();
  for (const source of Array.isArray(meta.sources) ? meta.sources : []) {
    if (!source || typeof source !== "object") continue;
    const { level, text: words } = sourceState(source);
    // A disabled source was not asked, so it has no check time to show.
    const when = level === "off" ? "" : kstStamp(source.checked_at, state.now);
    list.append(el("li", { className: "source" },
      el("span", { className: `marker marker-${level}`, "aria-hidden": "true" }, level === "off" ? "○" : "●"),
      el("span", { className: "source-name" }, sourceName(source.id)),
      when ? el("span", { className: "source-time" }, `${when} KST`) : null,
      el("span", { className: `source-state state-${level}` }, words),
    ));
  }
}

function renderBoards(meta) {
  for (const row of boardRows(meta.boards)) {
    $("sources").append(el("li", { className: "source" },
      el("span", { className: `marker marker-${row.level}`, "aria-hidden": "true" }, row.level === "off" ? "○" : "●"),
      el("span", { className: "source-name" }, row.name),
      el("span", { className: `source-state state-${row.level}` }, row.text),
    ));
  }
}

// Boards the page lists and never reads: a link, then the reason, both as text.
function renderBoardLinks(meta) {
  const rows = boardLinks(meta.board_links);
  $("board-links").replaceChildren(...rows.map((b) => el("li", {},
    link(b.name, b.url),
    b.reason ? el("span", { className: "employer-note" }, b.reason) : null,
  )));
  $("board-links-group").hidden = rows.length === 0;
}

function renderEmployers(meta) {
  const groups = groupEmployers(meta.employers);
  const entry = (e) => el("li", {},
    link(e.name, e.url),
    el("span", { className: "employer-note" }, e.note),
  );
  for (const name of ["read", "unread", "linked"]) {
    $(`employers-${name}`).replaceChildren(...groups[name].map(entry));
    $(`employers-${name}-group`).hidden = groups[name].length === 0;
  }
  const summary = employerSummary(groups);
  $("employers").querySelector("summary").textContent = summary ? `Employers · ${summary}` : "Employers";
}

// ------------------------------------------------------------------ loading

async function getJson(path) {
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
}

function showFailure() {
  const status = $("status");
  status.hidden = false;
  status.className = "status status-failed";
  status.textContent = "Couldn't load today's board. Check your connection and reload the page; "
    + "if it still fails, the morning run may not have published yet, so try again later.";
  $("updated").textContent = "";
}

async function start() {
  setupTheme();
  $("today").textContent = new Intl.DateTimeFormat("en-GB", {
    weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Seoul",
  }).format(new Date());

  let meta, jobs;
  try {
    [meta, jobs] = await Promise.all([getJson("data/meta.json"), getJson("data/jobs.json")]);
    if (!meta || typeof meta !== "object" || !jobs || !Array.isArray(jobs.items)) {
      throw new Error("unexpected shape");
    }
  } catch {
    showFailure();
    return;
  }

  state.items = jobs.items;
  for (const f of Array.isArray(meta.fields) ? meta.fields : []) {
    if (f && typeof f.slug === "string") state.fieldNames.set(f.slug, text(f.name) || f.slug);
  }
  state.prefs = loadPrefs(storage(), meta);

  const stamp = kstStamp(meta.generated_at, state.now);
  $("updated").textContent = stamp ? `· updated ${stamp} KST` : "";
  const old = staleNotice(meta.generated_at, state.now);
  $("old-board").textContent = old;
  $("old-board").hidden = !old;

  buildFieldChips();
  wireStaticControls();
  render();
  renderSources(meta);
  renderBoards(meta);
  renderBoardLinks(meta);
  renderEmployers(meta);
}

start();
