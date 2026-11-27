// Pure logic for the Morning Board page. No DOM access: imported by app.js and by the tests.

export const PLACES = Object.freeze(["KR", "US", "CA", "UK", "GLOBAL"]);
export const PLACE_LABELS = { KR: "Korea", US: "US", CA: "Canada", UK: "UK", GLOBAL: "Remote" };
const PREFS_KEY = "morning-board:prefs";
const DAY_MS = 86400000;
const KST_OFFSET_MS = 9 * 3600000; // Korea keeps no daylight saving time.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const DEFAULT_PREFS = Object.freeze({
  fields: null, // null means every field
  regions: PLACES,
  directOnly: false,
  hideNoSponsor: false,
  remoteOnly: false,
  showOther: false,
});

const isStr = (v) => typeof v === "string";
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const strList = (v) => Array.isArray(v) && v.every(isStr);

function goodMatch(m) {
  return isObj(m) && isStr(m.field) && typeof m.score === "number" && Number.isFinite(m.score)
    && (m.why === undefined || strList(m.why));
}

function wellFormed(item) {
  return isObj(item) && isStr(item.id) && item.id !== "" && isStr(item.title) && item.title !== ""
    && Array.isArray(item.matches) && item.matches.every(goodMatch)
    && (item.eligible_regions === undefined || strList(item.eligible_regions));
}

function places(item) {
  const set = new Set(item.eligible_regions || []);
  if (isStr(item.region)) set.add(item.region);
  set.delete("UNKNOWN");
  return set;
}

// "shown" | "deselected" | "other" | "unknown"
function placeVerdict(item, prefs) {
  const where = places(item);
  const selected = new Set(prefs.regions);
  const known = PLACES.filter((r) => where.has(r));
  if (known.some((r) => selected.has(r))) return "shown";
  if (where.has("OTHER")) return prefs.showOther ? "shown" : "other";
  if (known.length) return "deselected";
  const allOn = PLACES.every((r) => selected.has(r));
  return allOn || prefs.showOther ? "shown" : "unknown";
}

function passesJobFilters(item, prefs) {
  if (prefs.directOnly && item.origin !== "direct") return false;
  if (prefs.hideNoSponsor && item.sponsorship === "no" && item.region !== "KR") return false;
  if (prefs.remoteOnly && item.remote !== "remote" && item.remote !== "remote_global") return false;
  return true;
}

function byScoreThenId(a, b) {
  return b.score - a.score || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}

// The card for an item under the selected fields, or null when no selected field matches.
function toCard(item, fields) {
  const wanted = new Set(fields || []);
  const hits = item.matches
    .filter((m) => wanted.has(m.field))
    .sort((a, b) => b.score - a.score || (a.field < b.field ? -1 : 1));
  if (!hits.length) return null;
  const why = [];
  for (const m of hits) for (const w of m.why || []) if (!why.includes(w)) why.push(w);
  return { ...item, score: hits[0].score, fieldTags: hits.map((m) => m.field), why };
}

function candidates(items, prefs) {
  const out = [];
  for (const item of Array.isArray(items) ? items : []) {
    if (!wellFormed(item) || item.paid === "no") continue;
    const card = toCard(item, prefs.fields);
    if (card && passesJobFilters(item, prefs)) out.push({ card, verdict: placeVerdict(item, prefs) });
  }
  return out;
}

export function selectCards(items, prefs) {
  return candidates(items, prefs)
    .filter((c) => c.verdict === "shown")
    .map((c) => c.card)
    .sort(byScoreThenId);
}

export function hiddenCount(items, prefs) {
  return candidates(items, prefs).filter((c) => c.verdict === "other" || c.verdict === "unknown").length;
}

export function rankCards(cards, limit = 10) {
  const sorted = [...cards].sort(byScoreThenId);
  const head = sorted.slice(0, Math.min(8, limit));
  const fields = new Set(head.flatMap((c) => c.fieldTags || []));
  const sources = new Set(head.map((c) => c.source_id));
  const rest = sorted.slice(head.length);
  const fresh = rest
    .filter((c) => (c.fieldTags || []).some((f) => !fields.has(f)) || !sources.has(c.source_id))
    .slice(0, Math.max(0, Math.min(2, limit - head.length)));
  const chosen = new Set([...head, ...fresh]);
  for (const c of rest) {
    if (chosen.size >= limit) break;
    chosen.add(c);
  }
  return [...chosen].sort(byScoreThenId);
}

// Milliseconds since the epoch, or NaN. A plain date ("2026-11-26") is read as that day in Seoul.
function toMs(iso) {
  if (!isStr(iso)) return NaN;
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return Date.parse(`${iso}T00:00:00+09:00`);
  if (!/^\d{4}-\d{2}-\d{2}T/.test(iso)) return NaN;
  return Date.parse(iso);
}

const kstDay = (ms) => Math.floor((ms + KST_OFFSET_MS) / DAY_MS);

export function ageLabel(iso, nowIso) {
  const then = toMs(iso), now = toMs(nowIso);
  if (Number.isNaN(then) || Number.isNaN(now)) return "";
  const days = kstDay(now) - kstDay(then);
  if (days <= 0) return "today";
  if (days < 14) return `${days}d`;
  return `${Math.floor(days / 7)}w`;
}

// "15:04" in Seoul time; "26 Nov 15:04" when that is not today in Seoul.
export function kstStamp(iso, nowIso) {
  const ms = toMs(iso);
  if (Number.isNaN(ms)) return "";
  const d = new Date(ms + KST_OFFSET_MS);
  const pad = (n) => String(n).padStart(2, "0");
  const clock = `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
  const now = toMs(nowIso);
  if (!Number.isNaN(now) && kstDay(now) === kstDay(ms)) return clock;
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${clock}`;
}

export function safeUrl(u) {
  if (!isStr(u) || u === "") return null;
  try {
    const { protocol } = new URL(u);
    return protocol === "http:" || protocol === "https:" ? u : null;
  } catch {
    return null;
  }
}

export function loadPrefs(storage, meta) {
  const allFields = isObj(meta) && Array.isArray(meta.fields)
    ? meta.fields.filter((f) => isObj(f) && isStr(f.slug)).map((f) => f.slug)
    : [];
  let stored = {};
  try {
    const parsed = JSON.parse(storage.getItem(PREFS_KEY));
    if (isObj(parsed)) stored = parsed;
  } catch {
    stored = {};
  }
  const keep = (value, known) => {
    const kept = Array.isArray(value) ? known.filter((k) => value.includes(k)) : [];
    return kept.length ? kept : [...known];
  };
  const flag = (name) => (typeof stored[name] === "boolean" ? stored[name] : DEFAULT_PREFS[name]);
  return {
    fields: keep(stored.fields, allFields),
    regions: keep(stored.regions, PLACES),
    directOnly: flag("directOnly"),
    hideNoSponsor: flag("hideNoSponsor"),
    remoteOnly: flag("remoteOnly"),
    showOther: flag("showOther"),
  };
}

export function savePrefs(storage, prefs) {
  try {
    storage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // Private windows and blocked storage: the page still works, it just forgets.
  }
}

const REMOTE_WORDS = { remote: "remote", remote_global: "remote · global", hybrid: "hybrid", onsite: "on-site" };

// The small text badges of a card, in order. Only "no sponsorship" carries a tone.
export function badges(item) {
  const out = [];
  if (item.origin === "direct") out.push({ text: "direct from employer" });
  else if (item.origin === "board") out.push({ text: "via job board · not verified" });
  if (REMOTE_WORDS[item.remote]) out.push({ text: REMOTE_WORDS[item.remote] });
  if (item.paid === "yes") out.push({ text: "paid" });
  else if (item.paid === "unknown") out.push({ text: "pay not stated" });
  if (item.region !== "KR") {
    if (item.sponsorship === "yes") out.push({ text: "sponsorship stated" });
    else if (item.sponsorship === "no") out.push({ text: "no sponsorship", tone: "warn" });
    else if (item.sponsorship === "unknown") out.push({ text: "visa not stated" });
    const mentions = strList(item.visa_mentions) ? item.visa_mentions : [];
    if (mentions.length) out.push({ text: `mentions ${mentions.join(", ")}` });
  }
  if (item.h1b_lottery_exempt === true) out.push({ text: "no H-1B lottery" });
  if (item.stale === true) out.push({ text: "from an earlier run" });
  return out;
}

const TAG_WORDS = { KR: "Korea", US: "US", CA: "CA", UK: "UK", GLOBAL: "remote · global" };

export function regionTag(item) {
  const where = places(item);
  const known = PLACES.filter((r) => where.has(r)).map((r) => TAG_WORDS[r]);
  if (known.length) return known.join(" · ");
  if (where.has("OTHER")) return "elsewhere";
  return "place unclear";
}

export function sourceState(source) {
  switch (source && source.status) {
    case "ok": return { level: "green", text: "ok" };
    case "empty": return { level: "amber", text: "empty" };
    case "partial": return { level: "amber", text: `partial: ${Number(source.failed) || 0} failed` };
    case "failed": return { level: "red", text: "failed" };
    case "disabled": return { level: "off", text: `disabled: ${isStr(source.reason) && source.reason ? source.reason : "off"}` };
    default: return { level: "amber", text: "unknown" };
  }
}

export function employerNote(entry) {
  const reason = isStr(entry.reason) ? entry.reason : "";
  const count = Number(entry.count) || 0;
  switch (entry.status) {
    case "ok": return `${count} on the board`;
    case "empty": return "no postings listed";
    case "failed": return "could not be read today";
    case "stale": return `could not be read today · ${count} from an earlier run`;
    default:
      if (reason.includes("page not confirmed")) return "page not confirmed";
      if (reason.includes("careers page not located")) return "careers page not located";
      if (reason.includes("adapter pending")) return "not read yet";
      return "link only";
  }
}
