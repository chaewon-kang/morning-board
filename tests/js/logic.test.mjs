import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  DEFAULT_PREFS,
  selectCards,
  rankCards,
  hiddenCount,
  ageLabel,
  safeUrl,
  loadPrefs,
  savePrefs,
  badges,
  regionTag,
  kstStamp,
  sourceState,
  groupEmployers,
  employerSummary,
  sourceName,
  staleNotice,
  descriptionOnlyCount,
  originBadge,
  employerLabel,
  boardRows,
  boardLinks,
  payLine,
  visaLines,
} from "../../public/js/logic.js";

const read = (name) =>
  JSON.parse(readFileSync(new URL(`./fixtures/sample/${name}`, import.meta.url), "utf8"));
const meta = read("meta.json");
const allItems = read("jobs.json").items;
// The board posting lives in the sample too, but the older tests count the employer postings only.
const BOARD_ID = "feed:example-board:1";
const items = allItems.filter((i) => i.id !== BOARD_ID);
const boardItem = allItems.find((i) => i.id === BOARD_ID);
const ALL_FIELDS = meta.fields.map((f) => f.slug);

const prefs = (over = {}) => ({ ...DEFAULT_PREFS, fields: ALL_FIELDS, ...over });
const ids = (cards) => cards.map((c) => c.id);
const byId = (id) => items.find((i) => i.id === id);

function memoryStorage(initial = {}) {
  const data = { ...initial };
  return {
    getItem: (k) => (k in data ? data[k] : null),
    setItem: (k, v) => { data[k] = String(v); },
    data,
  };
}

const throwingStorage = {
  getItem() { throw new Error("denied"); },
  setItem() { throw new Error("denied"); },
};

// ---------------------------------------------------------------- selectCards

test("an item matching two selected fields appears once with both tags", () => {
  const cards = selectCards(items, prefs());
  const hits = cards.filter((c) => c.id === "greenhouse:example-01:1");
  assert.equal(hits.length, 1);
  assert.deepEqual(hits[0].fieldTags, ["medical-ai", "health-product-planning"]);
  assert.equal(hits[0].score, 4.812);
  assert.deepEqual(hits[0].why, ["medical imaging", "machine learning", "clinical"]);
});

test("a card's score, tags and why come only from the selected fields", () => {
  const cards = selectCards(items, prefs({ fields: ["health-product-planning"] }));
  assert.deepEqual(ids(cards), ["greenhouse:example-01:1"]);
  assert.equal(cards[0].score, 2.104);
  assert.deepEqual(cards[0].fieldTags, ["health-product-planning"]);
  assert.deepEqual(cards[0].why, ["clinical"]);
});

test("why has no duplicates across matches", () => {
  const item = {
    ...byId("greenhouse:example-01:1"),
    matches: [
      { field: "medical-ai", score: 2, why: ["eeg", "sleep"] },
      { field: "neurotech", score: 3, why: ["sleep", "bci"] },
    ],
  };
  const [card] = selectCards([item], prefs());
  assert.deepEqual(card.fieldTags, ["neurotech", "medical-ai"]);
  assert.deepEqual(card.why, ["sleep", "bci", "eeg"]);
  assert.equal(card.score, 3);
});

test("cards are sorted by score, then by id", () => {
  const cards = selectCards(items, prefs());
  for (let i = 1; i < cards.length; i++) {
    const a = cards[i - 1], b = cards[i];
    assert.ok(a.score > b.score || (a.score === b.score && a.id < b.id));
  }
});

test("US-only remote is absent when only Remote is selected", () => {
  const cards = selectCards(items, prefs({ regions: ["GLOBAL"] }));
  assert.ok(!ids(cards).includes("greenhouse:example-02:2"));
  assert.deepEqual(ids(cards), ["greenhouse:example-06:6"]);
});

test("a US+CA item shows when only Canada is selected", () => {
  const cards = selectCards(items, prefs({ regions: ["CA"] }));
  assert.ok(ids(cards).includes("greenhouse:example-03:3"));
  assert.ok(ids(cards).includes("greenhouse:example-10:10"));
  assert.ok(!ids(cards).includes("greenhouse:example-01:1"));
});

test("OTHER is hidden by default and counted by hiddenCount", () => {
  const other = "greenhouse:example-04:4";
  assert.ok(!ids(selectCards(items, prefs())).includes(other));
  assert.equal(hiddenCount(items, prefs()), 1);
  const shown = prefs({ showOther: true });
  assert.ok(ids(selectCards(items, shown)).includes(other));
  assert.equal(hiddenCount(items, shown), 0);
});

test("UNKNOWN shows only with all five places on", () => {
  const unknown = "greenhouse:example-05:5";
  assert.ok(ids(selectCards(items, prefs())).includes(unknown));
  const four = prefs({ regions: ["US", "CA", "UK", "GLOBAL"] });
  assert.ok(!ids(selectCards(items, four)).includes(unknown));
  // OTHER and UNKNOWN are both hidden by place rules now.
  assert.equal(hiddenCount(items, four), 2);
  // "show" turns on showOther, which also brings unknown places back.
  assert.ok(ids(selectCards(items, { ...four, showOther: true })).includes(unknown));
  assert.equal(hiddenCount(items, { ...four, showOther: true }), 0);
});

test("hiddenCount ignores items hidden by fields or by deselected places", () => {
  assert.equal(hiddenCount(items, prefs({ fields: ["ux-design"] })), 0);
  // The Korean item is hidden by the user's own choice, not by place rules.
  const noKorea = prefs({ regions: ["US", "CA", "UK", "GLOBAL"] });
  assert.ok(!ids(selectCards(items, noKorea)).includes("greenhouse:example-12:12"));
  assert.equal(hiddenCount(items, noKorea), 2);
});

test("nothing hides a card as unpaid, not even a paid value from an older board", () => {
  // Fix round 2: an older board may carry paid "no"; the card is shown like any other.
  const unpaid = { ...byId("greenhouse:example-04:4"), id: "x:unpaid", paid: "no" };
  const unpaidUs = { ...byId("greenhouse:example-01:1"), id: "x:unpaid-us", paid: "no" };
  const all = [...items, unpaid, unpaidUs];
  assert.ok(ids(selectCards(all, prefs())).includes("x:unpaid-us"));
  assert.ok(ids(selectCards(all, prefs({ showOther: true }))).includes("x:unpaid"));
  assert.equal(hiddenCount(all, prefs()), 2); // the OTHER one is hidden by place, as any OTHER card is
});

test("job filters: direct only, remote only", () => {
  const direct = ids(selectCards(items, prefs({ directOnly: true })));
  assert.ok(!direct.includes("greenhouse:example-09:9"));
  const remote = selectCards(items, prefs({ remoteOnly: true }));
  assert.deepEqual(ids(remote).sort(), [
    "greenhouse:example-02:2", "greenhouse:example-03:3", "greenhouse:example-06:6",
  ]);
});

test("a malformed item is skipped and the rest still come through", () => {
  const bad = [
    null,
    "text",
    { id: "x:1" },
    { ...byId("greenhouse:example-01:1"), id: "x:2", matches: "lots" },
    { ...byId("greenhouse:example-01:1"), id: "x:3", title: 42 },
    { ...byId("greenhouse:example-01:1"), id: "x:4", eligible_regions: "US" },
  ];
  const cards = selectCards([...bad, ...items], prefs());
  assert.equal(cards.length, selectCards(items, prefs()).length);
  assert.equal(hiddenCount([...bad, ...items], prefs()), 1);
  assert.deepEqual(selectCards("nope", prefs()), []);
});

// ---------------------------------------------------------------- rankCards

function card(id, score, field, source) {
  return { id, score, fieldTags: [field], source_id: source };
}

test("rankCards gives two of ten places to a field missing from the top eight", () => {
  const cards = [];
  for (let i = 0; i < 12; i++) cards.push(card(`a:${String(i).padStart(2, "0")}`, 20 - i, "medical-ai", "s:a"));
  cards.push(card("b:1", 1.5, "ux-design", "s:a"));
  cards.push(card("b:2", 1.2, "ux-design", "s:a"));
  const top = rankCards(cards, 10);
  assert.equal(top.length, 10);
  assert.deepEqual(ids(top.slice(0, 8)), ids(cards.slice(0, 8)));
  assert.deepEqual(ids(top.filter((c) => c.fieldTags[0] === "ux-design")), ["b:1", "b:2"]);
});

test("rankCards also makes room for a source missing from the top eight", () => {
  const cards = [];
  for (let i = 0; i < 12; i++) cards.push(card(`a:${String(i).padStart(2, "0")}`, 20 - i, "medical-ai", "s:a"));
  cards.push(card("c:1", 0.5, "medical-ai", "s:c"));
  const top = ids(rankCards(cards, 10));
  assert.ok(top.includes("c:1"));
  assert.ok(top.includes("a:08"));
  assert.ok(!top.includes("a:09"));
});

test("rankCards fills by score when nothing is missing, and handles short lists", () => {
  const cards = [card("a", 3, "f", "s"), card("b", 2, "f", "s"), card("c", 1, "f", "s")];
  assert.deepEqual(ids(rankCards(cards)), ["a", "b", "c"]);
  assert.deepEqual(rankCards([]), []);
});

test("rankCards order is stable for equal scores (by id)", () => {
  const cards = ["d", "b", "a", "c"].map((id) => card(id, 1, "f", "s"));
  assert.deepEqual(ids(rankCards(cards)), ["a", "b", "c", "d"]);
  assert.deepEqual(ids(rankCards([...cards].reverse())), ["a", "b", "c", "d"]);
});

// ---------------------------------------------------------------- safeUrl

test("safeUrl('javascript:alert(1)') === null", () => {
  assert.equal(safeUrl("javascript:alert(1)"), null);
  assert.equal(safeUrl("data:text/html,hi"), null);
  assert.equal(safeUrl("/relative"), null);
  assert.equal(safeUrl(""), null);
  assert.equal(safeUrl(null), null);
  assert.equal(safeUrl("https://example.org/jobs/1"), "https://example.org/jobs/1");
  assert.equal(safeUrl("http://example.org/"), "http://example.org/");
});

// ---------------------------------------------------------------- prefs

test("loadPrefs returns defaults when storage throws or holds corrupt JSON", () => {
  const defaults = { ...DEFAULT_PREFS, fields: ALL_FIELDS };
  assert.deepEqual(loadPrefs(throwingStorage, meta), defaults);
  assert.deepEqual(loadPrefs(memoryStorage({ "morning-board:prefs": "{not json" }), meta), defaults);
  assert.deepEqual(loadPrefs(memoryStorage({ "morning-board:prefs": "[1,2]" }), meta), defaults);
  assert.deepEqual(loadPrefs(memoryStorage({ "morning-board:prefs": "null" }), meta), defaults);
  assert.deepEqual(loadPrefs(memoryStorage(), meta), defaults);
  assert.deepEqual(loadPrefs(null, meta), defaults);
  assert.deepEqual(loadPrefs(memoryStorage(), null), { ...DEFAULT_PREFS, fields: [] });
});

test("DEFAULT_PREFS: all fields, five places, every filter off but title matches only", () => {
  assert.equal(DEFAULT_PREFS.fields, null);
  assert.deepEqual(DEFAULT_PREFS.regions, ["KR", "US", "CA", "UK", "GLOBAL"]);
  assert.equal(DEFAULT_PREFS.directOnly, false);
  assert.equal(DEFAULT_PREFS.hideCitizenship, false);
  assert.equal(DEFAULT_PREFS.hideNoSponsorship, false);
  assert.ok(!("visaOnly" in DEFAULT_PREFS));
  assert.ok(!("hideNoSponsor" in DEFAULT_PREFS));
  assert.equal(DEFAULT_PREFS.remoteOnly, false);
  assert.equal(DEFAULT_PREFS.showOther, false);
  assert.equal(DEFAULT_PREFS.titleOnly, true);
});

test("prefs round-trip, dropping fields and places that no longer exist", () => {
  const storage = memoryStorage();
  savePrefs(storage, prefs({ fields: ["ux-design", "gone"], regions: ["CA", "MARS"], remoteOnly: true }));
  const back = loadPrefs(storage, meta);
  assert.deepEqual(back.fields, ["ux-design"]);
  assert.deepEqual(back.regions, ["CA"]);
  assert.equal(back.remoteOnly, true);
  assert.equal(back.directOnly, false);
});

test("loadPrefs falls back per value when stored values are the wrong shape", () => {
  const storage = memoryStorage({
    "morning-board:prefs": JSON.stringify({ fields: ["gone"], regions: "US", directOnly: "yes", showOther: true }),
  });
  const back = loadPrefs(storage, meta);
  assert.deepEqual(back.fields, ALL_FIELDS);
  assert.deepEqual(back.regions, DEFAULT_PREFS.regions);
  assert.equal(back.directOnly, false);
  assert.equal(back.showOther, true);
});

test("old visa preferences are ignored and each new exclusion is remembered", () => {
  const storage = memoryStorage({
    "morning-board:prefs": JSON.stringify({ visaOnly: true, hideNoSponsor: true, remoteOnly: true }),
  });
  const back = loadPrefs(storage, meta);
  assert.ok(!("hideNoSponsor" in back) && !("visaOnly" in back));
  assert.equal(back.hideCitizenship, false);
  assert.equal(back.hideNoSponsorship, false);
  assert.equal(back.remoteOnly, true);
  for (const key of ["hideCitizenship", "hideNoSponsorship"]) {
    const chosen = { ...back, [key]: true };
    savePrefs(storage, chosen);
    assert.deepEqual(loadPrefs(storage, meta), chosen);
  }
});

test("savePrefs never throws", () => {
  assert.doesNotThrow(() => savePrefs(throwingStorage, prefs()));
  assert.doesNotThrow(() => savePrefs(null, prefs()));
});

// ---------------------------------------------------------------- ageLabel

test("ageLabel: same day 'today', 2 days '2d', 21 days '3w'", () => {
  const now = "2026-11-27T06:00:00+00:00";
  assert.equal(ageLabel("2026-11-27T01:00:00+00:00", now), "today");
  assert.equal(ageLabel("2026-11-25T06:00:00+00:00", now), "2d");
  assert.equal(ageLabel("2026-11-06T06:00:00+00:00", now), "3w");
});

test("ageLabel: edges, future dates, plain dates and nonsense", () => {
  const now = "2026-11-27T06:00:00+00:00";
  assert.equal(ageLabel("2026-11-30T00:00:00+00:00", now), "today");
  assert.equal(ageLabel("2026-11-14T06:00:00+00:00", now), "13d");
  assert.equal(ageLabel("2026-11-13T06:00:00+00:00", now), "2w");
  assert.equal(ageLabel("2026-11-26", now), "1d");
  assert.equal(ageLabel(null, now), "");
  assert.equal(ageLabel("soon", now), "");
  assert.equal(ageLabel("2026-11-26", "garbage"), "");
});

test("ageLabel counts calendar days in Seoul", () => {
  // 23:30 UTC on the 26th is already the 27th in Seoul.
  assert.equal(ageLabel("2026-11-26T23:30:00+00:00", "2026-11-27T01:00:00+00:00"), "today");
  // 14:00 UTC on the 26th is 23:00 on the 26th in Seoul; 15:30 UTC is the 27th.
  assert.equal(ageLabel("2026-11-26T14:00:00+00:00", "2026-11-26T15:30:00+00:00"), "1d");
});

// ---------------------------------------------------------------- labels

test("badges say only what the data says, in a fixed order", () => {
  const texts = (item) => badges(item).map((b) => b.text);
  assert.deepEqual(texts(byId("greenhouse:example-01:1")), ["direct from employer", "on-site"]);
  assert.deepEqual(texts(byId("greenhouse:example-09:9")), ["via job board · not verified", "on-site"]);
  assert.deepEqual(texts(byId("greenhouse:example-11:11")), ["direct from employer", "on-site", "no H-1B lottery"]);
  assert.deepEqual(texts(byId("greenhouse:example-07:7")), ["direct from employer", "on-site", "from an earlier run"]);
  assert.deepEqual(texts(byId("greenhouse:example-06:6")), ["direct from employer", "remote · global"]);
  assert.deepEqual(texts({ ...byId("greenhouse:example-06:6"), remote: "hybrid" })[1], "hybrid");
  assert.deepEqual(texts({ ...byId("greenhouse:example-06:6"), remote: "unknown" }), ["direct from employer"]);
});

test("no badge carries a tone, and none says paid, sponsorship, safe or verified", () => {
  for (const item of allItems) {
    for (const b of badges(item)) {
      assert.deepEqual(Object.keys(b), ["text"]);
      assert.ok(!/\bpaid\b|pay not stated|sponsor|visa/i.test(b.text), b.text);
      assert.ok(!/\bsafe\b|\btrusted\b/i.test(b.text));
      assert.ok(!/verified/i.test(b.text.replace("not verified", "")));
    }
  }
  // Yesterday's verdicts on an old board are not shown either.
  const old = { ...byId("greenhouse:example-01:1"), sponsorship: "yes", paid: "yes" };
  assert.deepEqual(badges(old).map((b) => b.text), ["direct from employer", "on-site"]);
});

// ---------------------------------------------------------------- quotes

const visaTexts = (item) => visaLines(item).map((l) => l.text);

test("the visa line quotes the posting, one line per quote, in typographic quotes", () => {
  assert.deepEqual(visaLines(byId("greenhouse:example-01:1")), [
    { text: "visa: “Applicants must be authorized to work in the United States.”", quoted: true },
  ]);
  assert.deepEqual(visaTexts(byId("greenhouse:example-03:3")), [
    "visa: “We sponsor H-1B visas for this role.”",
    "visa: “Visa questions are welcome during the first call.”",
    "+ 1 more visa sentence in the posting",
  ]);
});

test("a full pair of quotes says how many visa sentences it left out", () => {
  const base = byId("greenhouse:example-03:3");
  assert.deepEqual(visaLines({ ...base, visa_more: 3 }).at(-1), {
    text: "+ 3 more visa sentences in the posting", quoted: false,
  });
  for (const odd of [0, -1, "2", true, 1.5, undefined]) {
    assert.equal(visaLines({ ...base, visa_more: odd }).length, 2, String(odd));
  }
  // No quotes but a count: the sentences were found and not quoted, and the card says so.
  assert.deepEqual(visaTexts({ ...base, visa_quotes: [], visa_mentions: [], visa_more: 2 }),
    ["2 visa sentences in the posting, not quoted"]);
});

test("visa sentences found but not quoted are counted on the card, before any visa types named", () => {
  const base = byId("greenhouse:example-13:13");
  assert.deepEqual(visaLines({ ...base, visa_quotes: [], visa_mentions: [], visa_more: 1 }), [
    { text: "1 visa sentence in the posting, not quoted", quoted: false },
  ]);
  assert.deepEqual(visaTexts({ ...boardItem, visa_quotes: [], visa_mentions: ["H-1B"], visa_more: 2 }), [
    "2 visa sentences in the posting, not quoted", "visa: mentions H-1B",
  ]);
  for (const odd of [0, -1, "2", true, 1.5, undefined]) {
    assert.deepEqual(visaTexts({ ...base, visa_quotes: [], visa_mentions: [], visa_more: odd }), [], String(odd));
  }
});

test("Hide filters work separately and together, regardless of visa quotes", () => {
  const base = byId("greenhouse:example-13:13");
  const sample = [
    { ...base, id: "a", citizenship_required: true },
    { ...base, id: "b", no_visa_sponsorship: true },
    { ...base, id: "c", citizenship_required: true, no_visa_sponsorship: true },
    { ...base, id: "d", visa_quotes: ["Visa sponsorship available"] },
    { ...base, id: "e", visa_quotes: ["Do you require sponsorship?"] },
    { ...base, id: "f", visa_quotes: [], sponsorship: "no" },
    { ...base, id: "g", visa_quotes: ["Work authorization required"], no_visa_sponsorship: "false" },
  ];
  const shown = (options) => ids(selectCards(sample, prefs(options))).sort().join("");
  assert.equal(shown({}), "abcdefg");
  assert.equal(shown({ hideCitizenship: true }), "bdefg");
  assert.equal(shown({ hideNoSponsorship: true }), "adefg");
  assert.equal(shown({ hideCitizenship: true, hideNoSponsorship: true }), "defg");
});

test("with no quote the visa line names the visa types mentioned, and otherwise there is no line", () => {
  assert.deepEqual(visaLines(byId("greenhouse:example-02:2")), [{ text: "visa: mentions H-1B, J-1", quoted: false }]);
  // Never "not mentioned": no line means the board found no such wording, not that the employer said no.
  assert.deepEqual(visaLines(byId("greenhouse:example-13:13")), []);
  assert.deepEqual(visaLines(boardItem), []);
  for (const item of allItems) {
    for (const line of visaLines(item)) assert.ok(!/not mentioned/.test(line.text), line.text);
  }
});

test("the page says once what a missing visa or pay line means", () => {
  const html = readFileSync(new URL("../../public/index.html", import.meta.url), "utf8");
  assert.ok(html.includes("A visa or pay line is shown only when the board found such wording in the posting. "
    + "No line means none was found, not that the employer said no. "
    + "A quote is an excerpt: “…” marks where the same line of the posting goes on, "
    + "and the text around a quote may add conditions. "
    + "Posts that come from a job board (“via … · not verified”) are not quoted: "
    + "such a card gives only a count of visa sentences and never a pay line, whatever the post says. "
    + "The Hide filters look for explicit restrictions. A job that stays visible may still have restrictions. Unpaid roles can appear here."));
  assert.ok(!html.includes("visaOnly"));
  assert.ok(html.includes('data-pref="hideCitizenship"') && html.includes('data-pref="hideNoSponsorship"'));
});

test("a Korean posting carries no visa line", () => {
  const kr = { ...byId("greenhouse:example-12:12"), visa_quotes: ["비자 지원 가능"], visa_mentions: ["E-7"], visa_more: 1 };
  assert.deepEqual(visaLines(kr), []);
});

test("odd quote data never breaks the visa line", () => {
  const base = byId("greenhouse:example-13:13");
  assert.deepEqual(visaTexts({ ...base, visa_quotes: "We sponsor visas." }), []);
  assert.deepEqual(visaTexts({ ...base, visa_quotes: [3] }), []);
  assert.deepEqual(visaTexts({ ...base, visa_quotes: ["", "a", "b", "c"] }), ["visa: “a”", "visa: “b”"]);
});

test("the pay line quotes the stated pay, and is absent when nothing is stated", () => {
  assert.equal(payLine(byId("greenhouse:example-06:6")), "pay: “$120,000 - $150,000 per year”");
  assert.equal(payLine(byId("greenhouse:example-01:1")), "");
  assert.equal(payLine({ ...byId("greenhouse:example-01:1"), pay_quote: 5 }), "");
});

test("a board from before quotes renders: no pay line, and a visa line only for a mention", () => {
  const old = byId("greenhouse:example-09:9");
  assert.ok(!("visa_quotes" in old) && !("pay_quote" in old) && !("visa_more" in old));
  assert.equal(payLine(old), "");
  assert.deepEqual(visaTexts(old), []);
  assert.deepEqual(visaTexts({ ...old, visa_mentions: ["J-1"] }), ["visa: mentions J-1"]);
});

test("regionTag names the known places, never a bare UNKNOWN", () => {
  assert.equal(regionTag(byId("greenhouse:example-01:1")), "US");
  assert.equal(regionTag(byId("greenhouse:example-03:3")), "US · CA");
  assert.equal(regionTag(byId("greenhouse:example-06:6")), "remote · global");
  assert.equal(regionTag(byId("greenhouse:example-04:4")), "elsewhere");
  assert.equal(regionTag(byId("greenhouse:example-05:5")), "place unclear");
  assert.equal(regionTag(byId("greenhouse:example-12:12")), "Korea");
});

test("kstStamp shows Seoul time, with the date when it is not today", () => {
  assert.equal(kstStamp("2026-11-27T06:00:00+00:00", "2026-11-27T07:00:00+00:00"), "15:00");
  assert.equal(kstStamp("2026-11-26T06:04:00+00:00", "2026-11-27T07:00:00+00:00"), "26 Nov 15:04");
  assert.equal(kstStamp("nope", "2026-11-27T07:00:00+00:00"), "");
});

test("sourceState puts each state into words", () => {
  const [gh, saramin] = meta.sources;
  assert.deepEqual(sourceState(gh), { level: "amber", text: "partial: 2 failed" });
  assert.deepEqual(sourceState(saramin), { level: "off", text: "disabled: no key" });
  assert.deepEqual(sourceState({ status: "ok" }), { level: "green", text: "ok" });
  assert.deepEqual(sourceState({ status: "empty" }), { level: "amber", text: "empty" });
  assert.deepEqual(sourceState({ status: "failed" }), { level: "red", text: "failed" });
  assert.deepEqual(sourceState({ status: "weird" }), { level: "amber", text: "unknown" });
});

test("groupEmployers: read, could not be read, linked only, each with an honest note", () => {
  const odd = { ...meta.employers[1], name: "Example Odd Lab", status: "partial" };
  const groups = groupEmployers([...meta.employers, odd]);
  const view = (list) => list.map((e) => [e.name, e.note]);
  assert.deepEqual(view(groups.read), [
    ["Example Design Studio", "1 on the board"],
    ["Example Diagnostics Co", "1 on the board"],
    ["Example Genomics Works", "1 on the board"],
    ["Example Health Models", "1 on the board"],
    ["Example Imaging Institute", "2 on the board"],
    ["Example Pathology Group", "1 on the board"],
    ["Example Quiet Lab", "no postings today"],
    ["Example Records Lab", "2 on the board"],
    ["Example Sleep Lab", "2 on the board"],
    ["Example Staffing Board", "1 on the board"],
    ["Example University Hospital Lab", "1 on the board"],
  ]);
  assert.deepEqual(view(groups.unread), [
    ["Example Cell Atlas", "showing postings from an earlier run"],
    ["Example Odd Lab", "state unknown"],
    ["Example Slow Lab", "could not be read"],
  ]);
  assert.deepEqual(view(groups.linked), [["Example Pending Lab", "link only"]]);
  assert.equal(groups.read[0].url, "https://example.org/design");
  assert.equal(employerSummary(groups), "11 read today · 3 could not be read · 1 linked only");
  assert.equal(employerSummary(groupEmployers(meta.employers.filter((e) => e.status === "ok"))), "10 read today");
});

test("groupEmployers skips malformed rows and reads link-only reasons", () => {
  const linked = (reason) => groupEmployers([{ name: "L", status: "link-only", reason }]).linked[0].note;
  assert.equal(linked("link-only: page not confirmed (connection failed)"), "page not confirmed");
  assert.equal(linked("link-only: homepage only, page not confirmed (403)"), "page not confirmed");
  assert.equal(linked("link-only: homepage answered 200, careers page not located"), "careers page not located");
  assert.equal(linked("link-only: readable board, adapter pending (ashby)"), "not read yet");
  assert.equal(linked("link-only: page answered 200"), "link only");
  assert.equal(linked(undefined), "link only");
  const groups = groupEmployers([null, "x", { status: "ok" }, { name: 3 }]);
  assert.deepEqual(groups, { read: [], unread: [], linked: [] });
  assert.deepEqual(groupEmployers("nope"), { read: [], unread: [], linked: [] });
});

test("lookups keyed by data never reach the object prototype", () => {
  assert.equal(sourceName("constructor"), "constructor");
  assert.equal(sourceName("toString"), "toString");
  assert.equal(sourceName("greenhouse"), "Greenhouse");
  assert.equal(sourceName("saramin"), "사람인");
  const item = { ...byId("greenhouse:example-01:1"), remote: "constructor" };
  assert.deepEqual(badges(item).map((b) => b.text), ["direct from employer"]);
});

test("a timestamp with no offset is read as UTC", () => {
  // 20:00 UTC on the 26th is 05:00 on the 27th in Seoul, whatever the machine's zone.
  assert.equal(kstStamp("2026-11-26T20:00:00", "2026-11-27T01:00:00Z"), "05:00");
  assert.equal(kstStamp("2026-11-26T20:00", "2026-11-27T01:00:00Z"), "05:00");
  assert.equal(ageLabel("2026-11-26T20:00:00.5", "2026-11-27T01:00:00+00:00"), "today");
  assert.equal(ageLabel("2026-11-26T14:00:00", "2026-11-26T15:30:00"), "1d");
});

// ---------------------------------------------------------------- old board

test("staleNotice says nothing until the board is more than 36 hours old", () => {
  const made = "2026-11-27T06:00:00+00:00";
  assert.equal(staleNotice(made, "2026-11-28T17:00:00+00:00"), ""); // 35 hours
  assert.equal(staleNotice(made, "2026-11-28T19:00:00+00:00"),
    "This board was last updated 1 day ago. The daily run may have stopped."); // 37 hours
  assert.equal(staleNotice(made, "2026-12-02T06:00:00+00:00"),
    "This board was last updated 5 days ago. The daily run may have stopped.");
});

test("staleNotice is silent when either time cannot be read", () => {
  assert.equal(staleNotice(undefined, "2026-11-28T19:00:00+00:00"), "");
  assert.equal(staleNotice("soon", "2026-11-28T19:00:00+00:00"), "");
  assert.equal(staleNotice("2026-11-27T06:00:00+00:00", "nope"), "");
});

// ---------------------------------------------------------------- title matches only

const descOnly = (id, over = {}) => ({
  ...byId("greenhouse:example-01:1"),
  id,
  matches: [{ field: "medical-ai", score: 9, why: ["clinical"], title_hit: false }],
  ...over,
});

test("by default a card needs a keyword in its title", () => {
  const hidden = descOnly("x:desc-only");
  const mixed = descOnly("x:mixed", {
    matches: [
      { field: "medical-ai", score: 9, why: ["clinical"], title_hit: false },
      { field: "neurotech", score: 1, why: ["eeg"], title_hit: true },
    ],
  });
  const all = [...items, hidden, mixed];
  const shown = ids(selectCards(all, prefs()));
  assert.ok(!shown.includes("x:desc-only"));
  assert.ok(shown.includes("x:mixed"));
  assert.ok(ids(selectCards(all, prefs({ titleOnly: false }))).includes("x:desc-only"));
});

test("a title hit counts only for the selected fields", () => {
  const mixed = descOnly("x:mixed", {
    matches: [
      { field: "medical-ai", score: 9, why: ["clinical"], title_hit: false },
      { field: "neurotech", score: 1, why: ["eeg"], title_hit: true },
    ],
  });
  assert.deepEqual(selectCards([mixed], prefs({ fields: ["medical-ai"] })), []);
});

test("a match from an older board, without title_hit, counts as a title hit", () => {
  const old = { ...byId("greenhouse:example-01:1"), id: "x:old" };
  old.matches = old.matches.map(({ title_hit, ...m }) => m);
  assert.ok(ids(selectCards([old], prefs())).includes("x:old"));
});

test("descriptionOnlyCount counts what the title filter alone hides", () => {
  const all = [...items, descOnly("x:a"), descOnly("x:b"), descOnly("x:c", { region: "OTHER", eligible_regions: ["OTHER"] })];
  assert.equal(descriptionOnlyCount(all, prefs()), 2); // x:c is hidden by place anyway
  assert.equal(descriptionOnlyCount(all, prefs({ titleOnly: false })), 0);
  assert.equal(descriptionOnlyCount(items, prefs()), 0);
});

test("titleOnly is remembered, and defaults to on", () => {
  const storage = memoryStorage();
  assert.equal(loadPrefs(storage, meta).titleOnly, true);
  savePrefs(storage, prefs({ titleOnly: false }));
  assert.equal(loadPrefs(storage, meta).titleOnly, false);
});

// ---------------------------------------------------------------- boards

test("the origin badge never lets a board posting read as direct, or the reverse", () => {
  assert.equal(originBadge({ origin: "direct", source_name: "" }), "direct from employer");
  assert.equal(originBadge({ origin: "board", source_name: "NeuroStars" }), "via NeuroStars · not verified");
  assert.equal(originBadge({ origin: "board", source_name: "" }), "via job board · not verified");
  assert.equal(originBadge({ origin: "board" }), "via job board · not verified");
  // A board's name on a direct item changes nothing; an unknown origin gets no badge at all.
  assert.equal(originBadge({ origin: "direct", source_name: "NeuroStars" }), "direct from employer");
  assert.equal(originBadge({ origin: "elsewhere", source_name: "X" }), "");
  assert.equal(originBadge({ origin: "board", source_name: 7 }), "via job board · not verified");
});

test("a board item's badges start with 'via <board> · not verified'", () => {
  assert.equal(boardItem.origin, "board");
  assert.deepEqual(badges(boardItem).map((b) => b.text), ["via Example Jobs Board · not verified"]);
});

test("a posting with no employer says so, and is still a card", () => {
  assert.equal(employerLabel(boardItem), "employer not stated");
  assert.equal(employerLabel({ org: "" }), "employer not stated");
  assert.equal(employerLabel({}), "employer not stated");
  assert.equal(employerLabel({ org: "Example Lab" }), "Example Lab");
  const cards = selectCards(allItems, prefs());
  const found = cards.find((c) => c.id === BOARD_ID);
  assert.ok(found, "an empty org must not make an item malformed");
  assert.equal(regionTag(found), "place unclear");
});

test("yesterday's board, with no source_name and no boards, reads exactly as before", () => {
  const old = { ...byId("greenhouse:example-09:9") };
  delete old.source_name;
  assert.deepEqual(badges(old).map((b) => b.text), ["via job board · not verified", "on-site"]);
  const direct = { ...byId("greenhouse:example-01:1") };
  delete direct.source_name;
  assert.equal(badges(direct)[0].text, "direct from employer");
  assert.ok(ids(selectCards([old, direct], prefs())).includes(old.id));
  assert.deepEqual(boardRows(undefined), []);
  assert.deepEqual(boardRows(null), []);
  assert.deepEqual(boardRows([]), []);
});

test("boardLinks lists the boards the page does not read, keeping only safe addresses", () => {
  const links = [
    { name: "HigherEdJobs", url: "https://www.higheredjobs.com/", reason: "no feed asked for; terms not read" },
    { name: "Evil", url: "javascript:alert(1)", reason: "x" },
    { name: "Relative", url: "/jobs", reason: "x" },
    { name: "", url: "https://example.org/", reason: "x" },
    null,
    { name: "No reason", url: "http://example.org/" },
  ];
  assert.deepEqual(boardLinks(links), [
    { name: "HigherEdJobs", url: "https://www.higheredjobs.com/", reason: "no feed asked for; terms not read" },
    { name: "No reason", url: "http://example.org/", reason: "" },
  ]);
  // An older meta.json has no board_links: the list is empty and nothing breaks.
  for (const old of [undefined, null, "x", {}, meta.board_links]) assert.deepEqual(boardLinks(old), []);
});

test("the page has a place for the boards it does not read, hidden until there are some", () => {
  const html = readFileSync(new URL("../../public/index.html", import.meta.url), "utf8");
  assert.match(html, /<section id="board-links-group"[^>]*hidden>/);
  assert.ok(html.includes(">Job boards this page does not read</h2>"));
  assert.ok(html.includes('<ul id="board-links"'));
});

test("boardRows gives each board the same marker and words as a hiring system", () => {
  assert.deepEqual(boardRows(meta.boards), [
    { name: "Example Jobs Board", level: "green", text: "ok", id: "example-board" },
  ]);
  const rows = boardRows([
    { id: "a", name: "A", status: "failed" },
    { id: "b", name: "B", status: "partial", failed: 1 },
    { id: "c", name: "C" },
    null,
    { id: "d" },
    { id: "e", name: "E", status: "disabled", reason: "no key" },
  ]);
  assert.deepEqual(rows.map((r) => [r.name, r.level, r.text]), [
    ["A", "red", "failed"], ["B", "amber", "partial: 1 failed"], ["C", "amber", "unknown"],
    ["E", "off", "disabled: no key"],
  ]);
});

test("a remembered field that was deleted is ignored, and a new field is offered but not yet chosen", () => {
  const grown = { ...meta, fields: [...meta.fields, { slug: "brand-new", name: "Brand new" }] };
  const storage = memoryStorage();
  savePrefs(storage, prefs({ fields: ["ux-design", "deleted-since"] }));
  const back = loadPrefs(storage, grown);
  assert.deepEqual(back.fields, ["ux-design"]);
  assert.ok(grown.fields.some((f) => f.slug === "brand-new"));
  // The page still builds its board from a prefs list that names a field nobody has any more.
  const withGhost = selectCards(items, prefs({ fields: ["ux-design", "deleted-since"] }));
  assert.deepEqual(withGhost, selectCards(items, prefs({ fields: ["ux-design"] })));
  assert.deepEqual(selectCards(items, prefs({ fields: ["deleted-since"] })), []);
});
