"""What a posting says about place, remote arrangement, visas and pay.

The board quotes and never concludes from prose (QUESTIONS.md Q28). The region
and the remote arrangement come only from the location line and the hiring
system's own workplace setting; visas and pay are quoted as the posting words
them, marked "… " and " …" wherever a quote does not reach its line's ends.
Nothing read from prose hides a job. Vocabulary lives in config/regions.yaml and
config/visa.yaml.
"""

import re
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from .models import ConfigError, Employer, Item
from .text import PAY_FIELD, norm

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
        if code not in abbreviations:  # "either" and "alone_is_either" name the place it abbreviates
            raise ConfigError(f"{where}: code_cities {code!r} must also be listed under a region's abbreviations")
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
# The place itself is worldwide: once the arrangement words and their dashes,
# commas and brackets are set aside, nothing but one of these words is left
# ("Remote - Global", "Worldwide", "Remote (Anywhere)"; not "Global Health Center").
_WORLDWIDE = re.compile(r"worldwide|world-wide|global|anywhere")
_NOT_A_PLACE = re.compile(rf"{_ARRANGEMENT}|[\s\-–—:,;()/|]+")


def classify_remote(location_raw: str, text: str) -> str:
    """onsite | hybrid | remote | remote_global | unknown, from the provider's
    setting and the location line only; the description never decides. When
    they name different arrangements, or the location names two, "unknown".
    Remote is "remote_global" only when the place itself is worldwide."""
    loc = norm(location_raw)
    kinds = {kind for kind, p in _LOCATION_WORDS.items() if p.search(loc)}
    provided = _PROVIDER.fullmatch(norm(text.split("\n", 1)[0]))
    if provided:
        kinds.add(_PROVIDER_VALUE[provided.group(1)])
    if len(kinds) != 1:
        return "unknown"
    (kind,) = kinds
    return "remote_global" if kind == "remote" and _WORLDWIDE.fullmatch(_NOT_A_PLACE.sub("", loc)) else kind


# -------------------------------------------------------------- quotations

_LEAD = re.compile(r"^[\s\-–—*•◦▪●■‣∙]+")  # the mark that opens a list item
_INLINE_BULLET = re.compile(r"[•◦▪●■‣∙]")
# A sentence ends only where that is certain: "." or "!" (a closing quote or
# bracket may follow), whitespace, then an uppercase letter (an opening quote
# or bracket may come first). The word before the point must be an ordinary
# lowercase word and every bracket opened before it closed, so a capitalised
# word, an initialism, a number or one letter never ends a sentence. A
# question keeps the answer written after it on its line.
_BOUNDARY = re.compile(r"[.!][\"'”’)\]]*\s+(?=[\"'“‘(\[]?[A-Z])")
_LAST_WORD = re.compile(r"(?:^|\s)[\"'“‘(\[]*(\S*?)[\"'”’)\]]*[.!][\"'”’)\]]*$")
_LOWERCASE_ABBREVIATIONS = frozenset(
    "approx incl excl est dept etc vs no fig min max hrs yrs ext tel ca cf al misc avg".split())
# For matching only, every hyphen-like character counts as "-". A one-for-one
# replacement keeps positions, so a quote is still taken from the posting's own text.
_HYPHENS = str.maketrans(dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"))
QUOTE_LIMIT = 240


def _lines(text: str) -> list[str]:
    """The non-empty lines of the text, the bullet mark that opens a line
    removed, whitespace collapsed. Only a real line break ends a line: a
    bullet character inside a line is ordinary text."""
    lines = (_SPACES.sub(" ", _LEAD.sub("", line)).strip() for line in text.split("\n"))
    return [line for line in lines if line]


def _last_word_ends(tail: str) -> bool:
    """`tail` is the last word of a stretch, up to and with its point: is it
    an ordinary lowercase word, so that the point ends a sentence?"""
    word = _LAST_WORD.search(tail)
    return (bool(word) and word.group(1).isascii() and word.group(1).isalpha() and word.group(1).islower()
            and word.group(1) not in _LOWERCASE_ABBREVIATIONS)


def _split(line: str) -> list[str]:
    """The sentences of one line (whitespace already collapsed to single
    spaces). Linear in the line's length: the brackets are counted as the
    scan goes, and only the last word before each point is looked at."""
    out, start, pos, rounds, squares = [], 0, 0, 0, 0
    for m in _BOUNDARY.finditer(line):
        seen = line[pos:m.end()]
        rounds += seen.count("(") - seen.count(")")
        squares += seen.count("[") - seen.count("]")
        pos = end = m.end()
        while end > start and line[end - 1].isspace():
            end -= 1
        space = line.rfind(" ", start, end)
        if rounds <= 0 and squares <= 0 and _last_word_ends(line[space if space >= 0 else start:end]):
            out.append(line[start:end])
            start, rounds, squares = m.end(), 0, 0
    out.append(line[start:])
    return [s for s in (_LEAD.sub("", p) for p in out) if s]


# A unit to quote: its text, whether it starts its line, whether it ends it.
Unit = tuple[str, bool, bool]


def _units(text: str) -> list[Unit]:
    out = []
    for line in _lines(text):
        parts = _split(line)
        out += [(part, n == 0, n == len(parts) - 1) for n, part in enumerate(parts)]
    return out


LEAD_MARK, TRAIL_MARK = "… ", " …"


def _quote(unit: Unit, start: int, end: int, limit: int = QUOTE_LIMIT) -> str:
    """The unit as a quote, marked "… " in front where it starts after its
    line's start and " …" behind where it stops before its line's end. A unit
    longer than `limit` is cut to a stretch that holds unit[start:end], on
    whitespace, and each cut is marked the same way. "" when no such cut exists:
    whether a point ends a sentence is a guess, and a wrong guess can then only
    give a shorter, marked quote, never a silent one."""
    text, first, last = unit
    lo, hi = 0, len(text)
    if len(text) > limit:
        if end - start > limit:
            return ""
        lo = max(0, min(start - (limit - (end - start)) // 2, len(text) - limit))
        hi = lo + limit
        if lo > 0 and text[lo - 1] != " ":
            lo = text.find(" ", lo) + 1 or len(text)
        if hi < len(text) and text[hi] != " ":
            hi = max(text.rfind(" ", 0, hi), 0)
        if lo > start or hi < end:
            return ""
    lead = lo > 0 or not first
    trail = hi < len(text) or not last
    return (LEAD_MARK if lead else "") + text[lo:hi].strip() + (TRAIL_MARK if trail else "")


# ------------------------------------------------------------------- visa

_SPONSOR = re.compile(r"\bsponsor|스폰서", re.IGNORECASE)
_VISA = re.compile(r"\bvisas?\b|비자", re.IGNORECASE)


def _rank(sentence: str, rules: Rules) -> int | None:
    """Where a sentence stands among the quotes, or None when it is not about
    visas: (0) a sponsor with a visa term, (1) a visa or a named visa type,
    (2) another visa term, (3) boilerplate-shaped but naming a visa, a sponsor
    or a visa type, (4) a sponsor with only a context word. The skip list
    removes a sentence only when it names none of those three."""
    sentence = unicodedata.normalize("NFC", sentence).translate(_HYPHENS)
    sponsor = bool(_SPONSOR.search(sentence))
    visa = bool(_VISA.search(sentence)) or any(p.search(sentence) for _, p in rules.visa_types)
    if any(p.search(sentence) for p in rules.quote_terms):
        rank = 0 if sponsor else 1 if visa else 2
    elif visa:
        rank = 1
    elif sponsor and any(p.search(sentence) for p in rules.quote_context):
        rank = 4
    else:
        return None
    if rank < 4 and any(p.search(sentence) for p in rules.quote_skip):
        return 3 if sponsor or visa else None
    return rank


def _visa_anchor(sentence: str, rules: Rules) -> tuple[int, int]:
    """The span of the first wording that makes a sentence about visas."""
    plain = sentence.translate(_HYPHENS)
    spans = [m.span() for p in (*rules.quote_terms, _VISA, _SPONSOR, *(p for _, p in rules.visa_types))
             if (m := p.search(plain))]
    return min(spans) if spans else (0, 0)


def _visa_units(text: str, rules: Rules) -> list[tuple[int, Unit]]:
    """Each distinct unit about visas with its rank, best ranked first and in
    the posting's order within a rank."""
    found: list[tuple[int, Unit]] = []
    for unit in _units(text):
        rank = _rank(unit[0], rules)
        if rank is not None and unit[0] not in (u[0] for _, u in found):
            found.append((rank, unit))
    found.sort(key=lambda pair: pair[0])
    return found


def visa_count(text: str, rules: Rules) -> int:
    """How many sentences about visas the posting has, of ranks 0 to 3: what
    a card says in place of quotes it may not show."""
    return sum(1 for rank, _ in _visa_units(text, rules) if rank < 4)


def classify_visa(text: str, rules: Rules) -> tuple[tuple[str, ...], tuple[str, ...], int]:
    """(quotes, visa_mentions, more). At most two sentences about visas, as
    written, best ranked first and in the posting's order within a rank, and
    how many sentences of ranks 0 to 3 were left out (rank 4, a sponsor with
    only a context word, takes a slot left over and is never counted).
    Nothing is concluded from them."""
    found = _visa_units(text, rules)
    quotes: list[str] = []
    more = 0
    for rank, unit in found:
        quote = _quote(unit, *_visa_anchor(unit[0], rules)) if len(quotes) < 2 else ""
        if quote:
            quotes.append(quote)
        elif rank < 4:
            more += 1  # left out, or there but not quotable: a slot it could not fill goes to the next
    plain = unicodedata.normalize("NFC", text).translate(_HYPHENS)
    mentions = tuple(name for name, p in rules.visa_types if p.search(plain))
    return tuple(quotes), mentions, more


# -------------------------------------------------------------------- pay

# Nothing hides a job as unpaid. A sentence where "unpaid" stands with a role
# word is quoted as the pay line, for the reader to weigh.
_UNPAID = re.compile(r"\bunpaid\b|무급", re.IGNORECASE)
_ROLE_WORD = re.compile(
    r"\b(?:intern|internship|position|role|opportunity|placement|fellowship|traineeship|volunteer)s?\b"
    r"|인턴|근무|포지션",
    re.IGNORECASE,
)
# A pay line: a pay heading ("Pay" alone only before a colon), then a currency
# amount opening the rest of the line or the next non-empty line.
_PAY_HEADING = re.compile(
    r"(?:base salary range|base salary|salary range|salary|base pay range|base pay|pay range|pay(?=\s*:)"
    r"|hiring range|compensation range|compensation|hourly rate|hourly range)\b\s*:?\s*",
    re.IGNORECASE,
)
_OPENS_WITH_AMOUNT = re.compile(
    r"(?:[$£€₩]|\b(?:usd|cad|gbp|eur|krw)\b)\s?\d|\d[\d,.]*\s?(?:usd|cad|gbp|eur|krw)\b", re.IGNORECASE)
_BENEFIT = re.compile(
    r"\b(?:allowances?|bonus(?:es)?|budgets?|gifts?|referrals?|reimburse\w*|credits?|discounts?|stipends?|equity"
    r"|wellness|phone|internet|home office|learning|housing|commuter|childcare|parking|rent|mileage|grants?"
    r"|awards?|prizes?|tuition|fees?|subscriptions?|memberships?)\b",
    re.IGNORECASE,
)


def _from_start(rest: str) -> str:
    """The rest of a pay line, or the employer's pay field: its amount opens
    it (the label "pay:" stands for the heading), so a long one is cut only at
    its end, and one whose first word alone is too long gives no quote."""
    return _quote((rest, True, True), 0, len(rest.split(" ", 1)[0]))


def _pay_quote(text: str) -> str:
    last = _SPACES.sub(" ", text.rstrip().rsplit("\n", 1)[-1]).strip()
    if last.startswith(PAY_FIELD):
        return _from_start(last[len(PAY_FIELD):].strip())
    lines = _lines(text)
    for n, line in enumerate(lines):
        heading = _PAY_HEADING.match(line)
        if not heading:
            continue
        under = line[heading.end():] or (lines[n + 1] if n + 1 < len(lines) else "")
        # A benefit word beside the amount cancels the line ("$80,000 plus equity"); one in a
        # later item after an inline bullet ("$150K – $200K • Offers Equity") is left for the
        # reader, since the whole rest of the line is quoted.
        own = _INLINE_BULLET.split(under, 1)[0]
        if _OPENS_WITH_AMOUNT.match(under) and not _BENEFIT.search(line[:heading.end()]) and not _BENEFIT.search(own):
            return _from_start(under)
    for unit in _units(text):
        if (word := _UNPAID.search(unit[0])) and _ROLE_WORD.search(unit[0]):
            return _quote(unit, *word.span())
    return ""


def classify_pay(text: str) -> tuple[str, str]:
    """(paid, pay_quote). paid is always "unknown": nothing hides a job.
    pay_quote is the employer's own pay field, else the rest of a pay line as
    it stands, else the first sentence where "unpaid" (or 무급) stands with a
    role word, else ""."""
    return "unknown", _pay_quote(text)


# ------------------------------------------------------------------- item

def classify_item(item: Item, employer: Employer | None, rules: Rules, *, prior: str | None = None,
                  excerpts: bool = True) -> Item:
    """A labelled copy of `item`. The employer's region is the prior for the
    place; its lottery-exempt flag is copied. With no employer, `prior` (an
    employer's own feed region) is the prior; with neither there is none, so
    a posting without a place stays UNKNOWN. Visa wording is read for jobs
    only, and not quoted for Korean postings, where no visa is needed.

    With `excerpts` false (a board whose posts may not be shown, such as one
    under a licence that asks for it) nothing of the text is quoted: no pay
    quote and no visa quote, only `visa_more`, the count of visa sentences
    found, and the names of the visa types mentioned. A count and a name are
    labels, not the post's words."""
    prior = employer.region if employer else prior
    region, eligible = classify_region(item.location_raw, prior, rules)
    paid, pay_quote = classify_pay(item.description_text)
    changes = dict(
        region=region,
        eligible_regions=eligible,
        remote=classify_remote(item.location_raw, item.description_text),
        paid=paid,
        pay_quote=pay_quote if excerpts else "",
    )
    if employer:
        changes["h1b_lottery_exempt"] = employer.h1b_lottery_exempt
    if item.kind == "job":
        quotes, mentions, more = classify_visa(item.description_text, rules)
        changes["visa_mentions"] = mentions
        if region != "KR":
            if not excerpts:
                quotes, more = (), visa_count(item.description_text, rules)
            changes.update(visa_quotes=quotes, visa_more=more)
    return replace(item, **changes)
