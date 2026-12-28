// Pure logic for the Morning Board page. No DOM access: imported by app.js and by the tests.

export const PLACES = Object.freeze(["KR", "US", "CA", "UK", "GLOBAL"]);
const PREFS_KEY = "morning-board:prefs";
const DAY_MS = 86400000;
const KST_OFFSET_MS = 9 * 3600000; // Korea keeps no daylight saving time.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const DEFAULT_PREFS = Object.freeze({
  fields: null, // null means every field
  regions: PLACES,
  directOnly: false,
  hideCitizenship: false,
  hideNoSponsorship: false,
  remoteOnly: false,
  showOther: false,
  titleOnly: true, // only cards with a keyword in the title
});

const isStr = (v) => typeof v === "string";
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const strList = (v) => Array.isArray(v) && v.every(isStr);
// A table lookup by a value from the data: own keys only, so "constructor" finds nothing.
const lookup = (table, key) => (isStr(key) && Object.hasOwn(table, key) ? table[key] : undefined);

function goodMatch(m) {
  return isObj(m) && isStr(m.field) && typeof m.score === "number" && Number.isFinite(m.score)
    && (m.why === undefined || strList(m.why));
}

// A match from a board exported before title_hit existed counts as a title hit.
const titleHit = (m) => m.title_hit !== false;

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

// The posting's own sentences about visas: at most two non-empty strings, none on an old board.
const visaQuotes = (item) => (strList(item.visa_quotes) ? item.visa_quotes.filter((q) => q !== "").slice(0, 2) : []);
const visaMentions = (item) => (strList(item.visa_mentions) ? item.visa_mentions : []);

function passesJobFilters(item, prefs) {
  if (prefs.directOnly && item.origin !== "direct") return false;
  // Older boards lack these flags. Never infer a restriction from a missing quote.
  if (prefs.hideCitizenship && item.citizenship_required === true) return false;
  if (prefs.hideNoSponsorship && item.no_visa_sponsorship === true) return false;
  if (prefs.remoteOnly && item.remote !== "remote" && item.remote !== "remote_global") return false;
  return true;
}

function byScoreThenId(a, b) {
  return b.score - a.score || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}

// The card for an item under the selected fields, or null when no selected field matches
// (or, with titleOnly, when none of them found a keyword in the title).
function toCard(item, fields, titleOnly) {
  const wanted = new Set(fields || []);
  const hits = item.matches
    .filter((m) => wanted.has(m.field))
    .sort((a, b) => b.score - a.score || (a.field < b.field ? -1 : 1));
  if (!hits.length || (titleOnly && !hits.some(titleHit))) return null;
  const why = [];
  for (const m of hits) for (const w of m.why || []) if (!why.includes(w)) why.push(w);
  return { ...item, score: hits[0].score, fieldTags: hits.map((m) => m.field), why };
}

function candidates(items, prefs) {
  const out = [];
  for (const item of Array.isArray(items) ? items : []) {
    if (!wellFormed(item)) continue; // nothing hides a card as unpaid
    const card = toCard(item, prefs.fields, prefs.titleOnly);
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

// Cards that "title matches only" alone keeps off the page: they match only in the description.
export function descriptionOnlyCount(items, prefs) {
  if (!prefs.titleOnly) return 0;
  return selectCards(items, { ...prefs, titleOnly: false }).length - selectCards(items, prefs).length;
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

// Milliseconds since the epoch, or NaN. A plain date ("2026-11-26") is read as that day in Seoul;
// a timestamp with no offset is read as UTC, never in the browser's own zone.
function toMs(iso) {
  if (!isStr(iso)) return NaN;
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return Date.parse(`${iso}T00:00:00+09:00`);
  if (!/^\d{4}-\d{2}-\d{2}T/.test(iso)) return NaN;
  if (/T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(iso)) return Date.parse(`${iso}Z`);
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

const OLD_BOARD_MS = 36 * 3600000;

// One plain line when the board itself is old: the morning run has not published for a while.
export function staleNotice(generatedIso, nowIso) {
  const made = toMs(generatedIso), now = toMs(nowIso);
  if (Number.isNaN(made) || Number.isNaN(now) || now - made <= OLD_BOARD_MS) return "";
  const days = Math.max(1, Math.floor((now - made) / DAY_MS));
  return `This board was last updated ${days} ${days === 1 ? "day" : "days"} ago. The daily run may have stopped.`;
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
    hideCitizenship: flag("hideCitizenship"),
    hideNoSponsorship: flag("hideNoSponsorship"),
    remoteOnly: flag("remoteOnly"),
    showOther: flag("showOther"),
    titleOnly: flag("titleOnly"),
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

// Where a posting came from. A board posting is never "direct"; the board's name is
// shown when the data has one, else the generic words.
export function originBadge(item) {
  if (item.origin === "direct") return "direct from employer";
  if (item.origin === "board") {
    return `via ${isStr(item.source_name) && item.source_name !== "" ? item.source_name : "job board"} · not verified`;
  }
  return "";
}

// The employer's name, or the plain words when the posting does not give one.
export function employerLabel(item) {
  return isStr(item.org) && item.org !== "" ? item.org : "employer not stated";
}

// The small text badges of a card, in order. None carries a tone, and none
// judges what the posting says: visas and pay have lines of their own.
export function badges(item) {
  const out = [];
  const origin = originBadge(item);
  if (origin) out.push({ text: origin });
  const remote = lookup(REMOTE_WORDS, item.remote);
  if (remote) out.push({ text: remote });
  if (item.h1b_lottery_exempt === true) out.push({ text: "no H-1B lottery" });
  if (item.stale === true) out.push({ text: "from an earlier run" });
  return out;
}

const quoted = (text) => `“${text}”`;

// "pay: “<the stated pay>”", or "" when the posting states none (or the board predates quotes).
export function payLine(item) {
  return isStr(item.pay_quote) && item.pay_quote !== "" ? `pay: ${quoted(item.pay_quote)}` : "";
}

// The visa lines of a card: each quote on its own line, then how many more visa
// sentences the posting has; else the visa types the posting names; else no line
// at all, since a missing line means only that the board found no such wording.
// None for a Korean posting, where no visa is needed.
// With no quote but a count (a board whose posts are not quoted, or a sentence too long
// to quote), the card says how many visa sentences the posting has, then any visa types named.
export function visaLines(item) {
  if (item.region === "KR") return [];
  const quotes = visaQuotes(item);
  const more = Number.isInteger(item.visa_more) && item.visa_more > 0 ? item.visa_more : 0;
  const sentences = more === 1 ? "sentence" : "sentences";
  if (quotes.length) {
    const lines = quotes.map((q) => ({ text: `visa: ${quoted(q)}`, quoted: true }));
    if (more) lines.push({ text: `+ ${more} more visa ${sentences} in the posting`, quoted: false });
    return lines;
  }
  const lines = more ? [{ text: `${more} visa ${sentences} in the posting, not quoted`, quoted: false }] : [];
  const mentions = visaMentions(item);
  if (mentions.length) lines.push({ text: `visa: mentions ${mentions.join(", ")}`, quoted: false });
  return lines;
}

const TAG_WORDS = { KR: "Korea", US: "US", CA: "CA", UK: "UK", GLOBAL: "remote · global" };

export function regionTag(item) {
  const where = places(item);
  const known = PLACES.filter((r) => where.has(r)).map((r) => lookup(TAG_WORDS, r));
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

// One footer row per board of meta.boards, in order, with the marker and words of a hiring system.
export function boardRows(boards) {
  const out = [];
  for (const b of Array.isArray(boards) ? boards : []) {
    if (!isObj(b) || !isStr(b.name) || b.name === "") continue;
    out.push({ id: isStr(b.id) ? b.id : "", name: b.name, ...sourceState(b) });
  }
  return out;
}

// The boards the page lists but never reads (meta.board_links), in order: a name, a safe
// address and the reason. A row without a name or with an address safeUrl refuses is dropped;
// an older meta.json without the key gives an empty list.
export function boardLinks(links) {
  const out = [];
  for (const b of Array.isArray(links) ? links : []) {
    if (!isObj(b) || !isStr(b.name) || b.name === "") continue;
    const url = safeUrl(b.url);
    if (!url) continue;
    out.push({ name: b.name, url, reason: isStr(b.reason) ? b.reason : "" });
  }
  return out;
}

const SOURCE_NAMES = { greenhouse: "Greenhouse", lever: "Lever", ashby: "Ashby", saramin: "사람인" };

export function sourceName(id) {
  return lookup(SOURCE_NAMES, id) || (isStr(id) ? id : "");
}

function linkOnlyNote(reason) {
  const text = isStr(reason) ? reason : "";
  if (text.includes("page not confirmed")) return "page not confirmed";
  if (text.includes("careers page not located")) return "careers page not located";
  if (text.includes("adapter pending")) return "not read yet";
  return "link only";
}

// Employers in three groups, each sorted by name: read today (ok, empty); could not be
// read today (failed, stale, or any state the page does not know); linked only.
export function groupEmployers(employers) {
  const groups = { read: [], unread: [], linked: [] };
  for (const e of Array.isArray(employers) ? employers : []) {
    if (!isObj(e) || !isStr(e.name) || e.name === "") continue;
    const row = (note) => ({ name: e.name, url: e.careers_url, note });
    if (e.status === "ok") groups.read.push(row(`${Number(e.count) || 0} on the board`));
    else if (e.status === "empty") groups.read.push(row("no postings today"));
    else if (e.status === "link-only") groups.linked.push(row(linkOnlyNote(e.reason)));
    else if (e.status === "failed") groups.unread.push(row("could not be read"));
    else if (e.status === "stale") groups.unread.push(row("showing postings from an earlier run"));
    else groups.unread.push(row("state unknown"));
  }
  for (const list of Object.values(groups)) list.sort((a, b) => a.name.localeCompare(b.name));
  return groups;
}

// "24 read today · 2 could not be read · 54 linked only", leaving out any part that is zero.
export function employerSummary(groups) {
  return [
    [groups.read.length, "read today"],
    [groups.unread.length, "could not be read"],
    [groups.linked.length, "linked only"],
  ].filter(([n]) => n > 0).map(([n, words]) => `${n} ${words}`).join(" · ");
}
