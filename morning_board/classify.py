"""What a posting says about place, remote arrangement, visas and pay.

The board quotes and never concludes from prose (QUESTIONS.md Q28). The region
and the remote arrangement come only from the location line and the hiring
system's own workplace setting; visas and pay are quoted as the posting words
them. The one fact still read from prose is a plain statement that the role is
unpaid. Vocabulary lives in config/regions.yaml and config/visa.yaml.
"""

import re
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from .models import ConfigError, Employer, Item
from .text import norm

_REGION_KEYS = ("KR", "US", "CA", "UK", "OTHER")
_STRONG, _WEAK = "strong", "weak"


@dataclass(frozen=True)
class Rules:
    terms: dict  # casefolded term -> (region, _STRONG | _WEAK) or (candidate regions, "ambiguous")
    term_re: re.Pattern
    abbreviations: dict  # exact-case abbreviation -> region
    abbreviation_re: re.Pattern
    worldwide: tuple
    code_cities: dict  # two-letter code -> (region, cities of that country, cities that could be either, bare code is either)
    visa_types: tuple  # (name, compiled pattern)
    quote_terms: tuple  # a sentence with one of these is quoted
    quote_context: tuple  # words that let a bare "sponsor" count
    quote_skip: tuple  # boilerplate that is never quoted


# ---------------------------------------------------------------- loading

def _read(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as e:
        raise ConfigError(f"{path.name}: cannot read: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}: expected a mapping at the top level")
    return data


def _strings(data: dict, key: str, where: str) -> list[str]:
    value = data.get(key)
    if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):
        raise ConfigError(f"{where}: '{key}' must be a list of non-empty strings")
    return value


def _patterns(data: dict, key: str, where: str, flags=re.IGNORECASE) -> tuple:
    out = []
    for p in _strings(data, key, where):
        try:
            out.append(re.compile(p, flags))
        except re.error as e:
            raise ConfigError(f"{where}: '{key}' has a bad pattern {p!r}: {e}") from e
    return tuple(out)


def _term_regex(terms) -> re.Pattern:
    """Latin terms match as whole words; Korean and other caseless terms as substrings."""
    parts = []
    for t in sorted(terms, key=len, reverse=True):
        body = re.escape(t)
        parts.append(rf"(?<!\w){body}(?!\w)" if re.search(r"[a-z0-9]", t) else body)
    return re.compile("|".join(parts))


def _load_regions(path: Path):
    data = _read(path)
    where = path.name
    regions = data.get("regions")
    if not isinstance(regions, dict) or set(regions) - set(_REGION_KEYS) or not regions:
        raise ConfigError(f"{where}: 'regions' must be a mapping with keys from {_REGION_KEYS}")
    terms: dict = {}
    abbreviations: dict = {}

    def add(term: str, value: tuple):
        key = norm(term)
        if key in terms and terms[key] != value:
            raise ConfigError(f"{where}: {term!r} is listed twice with different meanings")
        terms[key] = value

    for region, body in regions.items():
        if not isinstance(body, dict):
            raise ConfigError(f"{where}: region {region} must be a mapping")
        for t in _strings(body, "names", f"{where} {region}"):
            add(t, (region, _STRONG))
        for t in _strings(body, "cities", f"{where} {region}"):
            add(t, (region, _WEAK))
        for a in _strings(body, "abbreviations", f"{where} {region}"):
            if abbreviations.get(a, region) != region:
                raise ConfigError(f"{where}: abbreviation {a!r} is listed twice with different meanings")
            abbreviations[a] = region
    ambiguous = data.get("ambiguous")
    if not isinstance(ambiguous, dict):
        raise ConfigError(f"{where}: 'ambiguous' must map each name to its candidate regions")
    for t, candidates in ambiguous.items():
        if not (isinstance(candidates, list) and candidates and set(candidates) <= set(_REGION_KEYS)):
            raise ConfigError(f"{where}: ambiguous {t!r} needs a list of regions from {_REGION_KEYS}")
        add(str(t), (tuple(candidates), "ambiguous"))
    abbr_alt = "|".join(re.escape(a) for a in sorted(abbreviations, key=len, reverse=True))
    # An abbreviation counts after a comma, dash, bracket or "Remote"/"in the", and only
    # when it ends the place ("ON SITE" is not Ontario).
    abbreviation_re = re.compile(
        rf"(?:^|[,(\-–—]\s*|(?i:\b(?:remote|in the|in|within the|within|across the|across))\s+)({abbr_alt})"
        r"(?=\s*(?:$|[,;)\-–—.(\d])|\s+(?i:only)\b|\s+(?:office|Office|HQ|hq|headquarters|Headquarters)\b)"
    )
    code_cities = {}
    table = data.get("code_cities")
    if not isinstance(table, dict):
        raise ConfigError(f"{where}: 'code_cities' must map each two-letter code to a region and its cities")
    for code, body in table.items():
        if not (isinstance(code, str) and re.fullmatch(r"[A-Z]{2}", code) and isinstance(body, dict)
                and body.get("region") in _REGION_KEYS):
            raise ConfigError(f"{where}: code_cities {code!r} needs a region from {_REGION_KEYS}")
        either = body.get("either", [])
        if either:
            either = _strings(body, "either", f"{where} {code}")
        code_cities[code] = (
            body["region"],
            frozenset(norm(c) for c in _strings(body, "cities", f"{where} {code}")),
            frozenset(norm(c) for c in either),
            body.get("alone_is_either") is True,
        )
    return (terms, _term_regex(terms), abbreviations, abbreviation_re, _patterns(data, "worldwide", where),
            code_cities)


def _load_visa(path: Path):
    data = _read(path)
    where = path.name
    types = data.get("visa_types")
    if not isinstance(types, list) or not types:
        raise ConfigError(f"{where}: 'visa_types' must be a non-empty list")
    visa_types = []
    for entry in types:
        if not (isinstance(entry, dict) and isinstance(entry.get("name"), str)
                and isinstance(entry.get("pattern"), str)):
            raise ConfigError(f"{where}: each visa type needs a 'name' and a 'pattern'")
        flags = 0 if entry.get("case_sensitive") else re.IGNORECASE
        try:
            visa_types.append((entry["name"], re.compile(entry["pattern"], flags)))
        except re.error as e:
            raise ConfigError(f"{where}: bad pattern for {entry['name']}: {e}") from e
    return (tuple(visa_types), _patterns(data, "quote_terms", where), _patterns(data, "quote_context", where),
            _patterns(data, "quote_skip", where))


def load_rules(root: Path) -> Rules:
    """Read config/regions.yaml and config/visa.yaml under `root`."""
    regions = _load_regions(Path(root) / "config" / "regions.yaml")
    visa = _load_visa(Path(root) / "config" / "visa.yaml")
    return Rules(*regions, *visa)


# ----------------------------------------------------------------- region

_SEGMENT_SPLIT = re.compile(r"\s*(?:[;/|&]|\band\b|\bor\b)\s*|(?<!,)\s+OR\s+")
_SPACES = re.compile(r"\s+")


# Words that name no place. A location made only of these (or empty) says
# nothing, so the employer's region may stand in for it.
_GENERIC = re.compile(
    r"\b(?:remote|hybrid|on-?site|on site|in-?office|in office|office|headquarters|hq"
    r"|multiple locations|various locations|flexible|tbd)\b|n/a"
)

_CITY_CODE = re.compile(r"(.+?),\s*([A-Z]{2})")
# An arrangement word before or after the place, with its dash, comma, colon or brackets.
_ARRANGEMENT = r"(?:remote|hybrid|on-?site|in-office)"
_AROUND = re.compile(rf"{_ARRANGEMENT}\s*\((.+)\)", re.IGNORECASE)
_LEADING = re.compile(rf"^{_ARRANGEMENT}\s*[-–—:,]\s*", re.IGNORECASE)
_TRAILING = re.compile(rf"\s*(?:[-–—:,]\s*{_ARRANGEMENT}|\(\s*{_ARRANGEMENT}\s*\))$", re.IGNORECASE)
_DASH = re.compile(r"\s+[-–—]\s+")


def _place(segment: str) -> str:
    """The place in one segment, with an arrangement word around it set aside:
    "Remote (Toronto, CA)", "Toronto, CA - Hybrid" and "Remote, Toronto, CA"
    are all "Toronto, CA"."""
    s = segment.strip()
    around = _AROUND.fullmatch(s)
    if around:
        s = around.group(1).strip()
    return _TRAILING.sub("", _LEADING.sub("", s))


def _coded(piece: str, rules: Rules) -> set[str]:
    """The regions of "<city>, <code>" with a city listed for that country code
    (code_cities in regions.yaml): "Toronto, CA" is Canada, not California. A
    city listed under `either` could be the country or the state, so it names
    both ("London, CA"), as does a bare code marked alone_is_either ("CA")."""
    if piece in rules.code_cities and rules.code_cities[piece][3]:
        return {rules.code_cities[piece][0], rules.abbreviations[piece]}
    m = _CITY_CODE.fullmatch(piece)
    if not (m and m.group(2) in rules.code_cities):
        return set()
    region, cities, either, _ = rules.code_cities[m.group(2)]
    city = norm(m.group(1))
    if city in cities:
        return {region}
    if city in either:
        return {region, rules.abbreviations[m.group(2)]}
    return set()


def _segment_hits(segment: str, rules: Rules) -> tuple[set[str], set[str]]:
    """Regions named by one place, and the candidate regions of any ambiguous
    name. A coded city or an explicit name or abbreviation beats a bare city.
    A place in two parts joined by a dash ("Remote US - Toronto, CA") names both."""
    coded: set[str] = set()
    rest = []
    for piece in _DASH.split(_place(segment)):
        found = _coded(piece, rules)
        coded |= found
        if not found:
            rest.append(piece)
    strong: set[str] = set()
    weak: set[str] = set()
    ambiguous: set[str] = set()
    for piece in rest:
        for m in rules.term_re.finditer(norm(piece)):
            region, kind = rules.terms[m.group(0)]
            if kind == _STRONG:
                strong.add(region)
            elif kind == _WEAK:
                weak.add(region)
            else:
                ambiguous |= set(region)
        for m in rules.abbreviation_re.finditer(piece):
            strong.add(rules.abbreviations[m.group(1)])
    if coded or strong:
        return coded | strong, set()
    if weak:
        return weak, set()
    return set(), ambiguous


def classify_region(location_raw: str, prior: str | None, rules: Rules) -> tuple[str, tuple[str, ...]]:
    """(region, eligible_regions). One listed place gives that region; several
    give UNKNOWN with the sorted candidates; an unlisted country gives OTHER;
    an empty or purely generic location ("Remote", "Hybrid") gives the prior;
    an ambiguous name takes the prior only if it is one of its candidates;
    any other unrecognised place is UNKNOWN, whatever the prior."""
    if prior == "UNKNOWN":
        prior = None
    text = _SPACES.sub(" ", unicodedata.normalize("NFC", location_raw)).strip()
    found: set[str] = set()
    candidates: set[str] = set()
    for segment in filter(None, _SEGMENT_SPLIT.split(text)):
        regions, amb = _segment_hits(segment, rules)
        found |= regions
        candidates |= amb
    if not found and not candidates and any(p.search(norm(text)) for p in rules.worldwide):
        return "GLOBAL", ("GLOBAL",)
    if candidates:
        if prior not in candidates:
            return "UNKNOWN", tuple(sorted(found))
        found.add(prior)
    if not found:
        generic_only = not re.search(r"\w", _GENERIC.sub(" ", norm(text)))
        return (prior, (prior,)) if prior and generic_only else ("UNKNOWN", ())
    if len(found) == 1:
        (only,) = found
        return only, (only,)
    return "UNKNOWN", tuple(sorted(found))


# ----------------------------------------------------------------- remote

# The provider's own setting: the Ashby and Lever adapters write it as the
# first line of the text, "Workplace type: <value>.".
_PROVIDER = re.compile(r"workplace type: (remote|hybrid|on-?site)\.")
_PROVIDER_VALUE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite"}
_LOCATION_WORDS = {
    "remote": re.compile(r"\bremote\b|\btelecommut|\bwork from home\b"),
    "hybrid": re.compile(r"\bhybrid\b"),
    "onsite": re.compile(r"\bon-?site\b|\bon site\b|\bin-?office\b|\bin office\b|\bin-person\b"),
}
_WORLDWIDE = re.compile(r"\bworldwide\b|\bworld-wide\b|\bglobal\b|\banywhere\b(?! in)")


def classify_remote(location_raw: str, text: str) -> str:
    """onsite | hybrid | remote | remote_global | unknown, from the provider's
    setting and the location line only; the description never decides. When
    they name different arrangements, or the location names two, "unknown"."""
    loc = norm(location_raw)
    kinds = {kind for kind, p in _LOCATION_WORDS.items() if p.search(loc)}
    provided = _PROVIDER.fullmatch(norm(text.split("\n", 1)[0]))
    if provided:
        kinds.add(_PROVIDER_VALUE[provided.group(1)])
    if len(kinds) != 1:
        return "unknown"
    (kind,) = kinds
    return "remote_global" if kind == "remote" and _WORLDWIDE.search(loc) else kind


# -------------------------------------------------------------- quotations

_BREAKS = re.compile(r"\n|[•◦▪●■‣∙]")  # a line (block, list item) or a bullet starts a new line
_LEAD = re.compile(r"^[\s\-–—*•◦▪●■‣∙]+")
# A sentence ends only where that is certain: "." or "!", whitespace, then an
# uppercase letter (an opening quote or bracket may come first), after an
# ordinary word. A question keeps the answer written after it on its line.
_BOUNDARY = re.compile(r"[.!]\s+(?=[\"'“‘(\[]?[A-Z])")
_ABBREVIATIONS = frozenset(
    "st dr mr ms mrs prof inc ltd co corp no vs etc approx est dept jr sr fig".split())


def _ordinary(word: str) -> bool:
    """A word that can end a sentence: not an initialism (U.S, Ph.D, e.g), a
    single letter, a number or a listed abbreviation."""
    word = word.lstrip("\"'“‘([")
    return (len(word) > 1 and "." not in word and not any(c.isdigit() for c in word)
            and word.casefold() not in _ABBREVIATIONS)


def _lines(text: str) -> list[str]:
    """The non-empty lines of the text, bullet marks removed, whitespace
    collapsed. A bullet character inside a line starts a new line too."""
    lines = (_SPACES.sub(" ", _LEAD.sub("", line)).strip() for line in _BREAKS.split(text))
    return [line for line in lines if line]


def _split(line: str) -> list[str]:
    out, start = [], 0
    for m in _BOUNDARY.finditer(line):
        if _ordinary(line[start:m.start()].rsplit(" ", 1)[-1]):
            out.append(line[start:m.start() + 1])
            start = m.end()
    out.append(line[start:])
    return [s for s in (_LEAD.sub("", p) for p in out) if s]


def _sentences(text: str) -> list[str]:
    return [s for line in _lines(text) for s in _split(line)]


def _cut(text: str, limit: int) -> str:
    """The text, or its head up to the last whitespace within `limit` and "…":
    a cut never falls inside a word or a number."""
    if len(text) <= limit:
        return text
    head = text[:limit + 1].rsplit(" ", 1)[0] if " " in text[:limit + 1] else text[:limit]
    return head.rstrip() + "…"


# ------------------------------------------------------------------- visa

QUOTE_LIMIT = 240
_SPONSOR = re.compile(r"\bsponsor|스폰서", re.IGNORECASE)
_VISA = re.compile(r"\bvisas?\b|비자", re.IGNORECASE)


def _rank(sentence: str, rules: Rules) -> int | None:
    """Where a sentence stands among the quotes, or None when it is not about
    visas: (0) a sponsor with a visa term, (1) a visa or a named visa type,
    (2) another visa term, (3) a sponsor with only a context word. Boilerplate
    words skip a sentence only when it names no visa, no sponsor and no visa type."""
    sentence = unicodedata.normalize("NFC", sentence)
    sponsor = bool(_SPONSOR.search(sentence))
    visa = bool(_VISA.search(sentence)) or any(p.search(sentence) for _, p in rules.visa_types)
    if not (sponsor or visa) and any(p.search(sentence) for p in rules.quote_skip):
        return None
    if any(p.search(sentence) for p in rules.quote_terms):
        return 0 if sponsor else 1 if visa else 2
    if visa:
        return 1
    if sponsor and any(p.search(sentence) for p in rules.quote_context):
        return 3
    return None


def classify_visa(text: str, rules: Rules) -> tuple[tuple[str, ...], tuple[str, ...], int]:
    """(quotes, visa_mentions, more). At most two sentences about visas, as
    written, best ranked first and in the posting's order within a rank, and
    how many more there were. Nothing is concluded from them."""
    found: list[tuple[int, str]] = []
    for s in _sentences(text):
        rank = _rank(s, rules)
        if rank is not None and s not in (f for _, f in found):
            found.append((rank, s))
    found.sort(key=lambda pair: pair[0])
    mentions = tuple(name for name, p in rules.visa_types if p.search(unicodedata.normalize("NFC", text)))
    return tuple(_cut(s, QUOTE_LIMIT) for _, s in found[:2]), mentions, max(len(found) - 2, 0)


# -------------------------------------------------------------------- pay

_UNPAID = re.compile(
    r"\bunpaid (?:internship|intern|position|role|volunteer|opportunity|externship|work|placement|traineeship)"
    r"|\bvolunteer (?:position|role|opportunity|basis)"
    r"|\bwithout (?:any )?(?:monetary )?compensation"
    r"|\bno (?:monetary )?compensation\b"
    r"|\buncompensated (?:position|role|internship)"
    r"|무급|자원봉사"
)
# Any currency amount, which keeps an "unpaid" statement from hiding the job
# ("Unpaid internship, with a $500 stipend"). A figure followed by a magnitude
# ("$50 million") is funding or revenue.
_AMOUNT = re.compile(
    r"(?:[$£€₩]|\b(?:usd|cad|gbp|eur|krw)\b)\s?\d[\d,.]*(?!\d|[\d,.]*\s?(?:million|billion|trillion|[mb]\b))"
    r"|\d[\d,.]*\s?(?:usd|cad|gbp|eur|krw)\b"
    r"|\d[\d,.]*\s?(?:만원|원)"
)

# The employer's own pay field, written by the Ashby and Lever adapters as the last line.
PAY_FIELD = "Pay (from the employer's pay field): "
# A tight pay line: a pay heading, then the amount on the same line or opening the next one.
_PAY_HEADING = re.compile(
    r"(?:base salary range|base salary|salary range|salary|base pay range|base pay|pay range|pay|hiring range"
    r"|compensation range|compensation|hourly rate|hourly range)\b\s*:?\s*",
    re.IGNORECASE,
)
_NUMBER = r"\d(?:[\d,.]*\d)?(?:\s?k\b)?"
_CODE = r"\b(?:usd|cad|gbp|eur|krw)\b"
_ONE = rf"(?:[$£€₩]|{_CODE})\s?{_NUMBER}|{_NUMBER}\s?{_CODE}"
_PERIOD = (r"\s*(?:(?:per|an|a)\s+|/\s?)(?:hour|hr|year|yr|annum|month|week)\b"
           r"|\s*(?:annually|hourly|monthly|yearly|per annum)\b")
_FIGURE = re.compile(
    rf"(?:{_ONE})(?:{_PERIOD})?(?:\s*(?:-|–|—|to)\s*(?:{_ONE}|{_NUMBER})(?:{_PERIOD})?)?(?:\s*{_CODE})?(?:{_PERIOD})?",
    re.IGNORECASE,
)
_BENEFIT = re.compile(
    r"\b(?:allowances?|bonus(?:es)?|budgets?|gifts?|referrals?|reimburse\w*|credits?|discounts?|stipends?|equity"
    r"|wellness|phone|internet|home office|learning|housing|commuter|childcare|parking|rent|mileage|grants?"
    r"|awards?|prizes?|tuition|fees?|subscriptions?|memberships?)\b",
    re.IGNORECASE,
)


def _pay_quote(text: str) -> str:
    last = _SPACES.sub(" ", text.rstrip().rsplit("\n", 1)[-1]).strip()
    if last.startswith(PAY_FIELD):
        return _cut(last[len(PAY_FIELD):].strip(), QUOTE_LIMIT)
    lines = _lines(text)
    for n, line in enumerate(lines):
        heading = _PAY_HEADING.match(line)
        if not heading:
            continue
        under = line[heading.end():] or (lines[n + 1] if n + 1 < len(lines) else "")
        figure = _FIGURE.match(under)
        if figure and not _BENEFIT.search(line) and not _BENEFIT.search(under):
            return _cut(figure.group(0), 80)
    return ""


def classify_pay(title: str, text: str) -> tuple[str, str]:
    """(paid, pay_quote). paid is "no" only for a plain statement that the role
    itself is unpaid and no amount anywhere; otherwise "unknown". pay_quote is
    the employer's own pay field verbatim, else the amount of a tight pay line
    as written, else ""."""
    body = norm(f"{title}. {text}")
    unpaid = _UNPAID.search(body) and not _AMOUNT.search(body)
    return ("no" if unpaid else "unknown"), _pay_quote(text)


# ------------------------------------------------------------------- item

def classify_item(item: Item, employer: Employer | None, rules: Rules, *, prior: str | None = None) -> Item:
    """A labelled copy of `item`. The employer's region is the prior for the
    place; its lottery-exempt flag is copied. With no employer, `prior` (an
    employer's own feed region) is the prior; with neither there is none, so
    a posting without a place stays UNKNOWN. Visa wording is read for jobs
    only, and not quoted for Korean postings, where no visa is needed."""
    prior = employer.region if employer else prior
    region, eligible = classify_region(item.location_raw, prior, rules)
    paid, pay_quote = classify_pay(item.title, item.description_text)
    changes = dict(
        region=region,
        eligible_regions=eligible,
        remote=classify_remote(item.location_raw, item.description_text),
        paid=paid,
        pay_quote=pay_quote,
    )
    if employer:
        changes["h1b_lottery_exempt"] = employer.h1b_lottery_exempt
    if item.kind == "job":
        quotes, mentions, more = classify_visa(item.description_text, rules)
        changes["visa_mentions"] = mentions
        if region != "KR":
            changes.update(visa_quotes=quotes, visa_more=more)
    return replace(item, **changes)
