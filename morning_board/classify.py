"""Rule-based labels for a posting: place, remote arrangement, visa wording, pay.

Nothing here guesses. "unknown" is an honest answer, and a false "yes" for
sponsorship is worse than an "unknown". Vocabulary lives in config/regions.yaml
and config/visa.yaml.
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
    terms: dict  # casefolded term -> (region, _STRONG | _WEAK) or ("")
    term_re: re.Pattern
    abbreviations: dict  # exact-case abbreviation -> region
    abbreviation_re: re.Pattern
    worldwide: tuple
    code_cities: dict  # two-letter code -> (region, frozenset of casefolded cities)
    positive: tuple
    positive_context: tuple
    negators: tuple
    negative: tuple
    visa_types: tuple  # (name, compiled pattern)
    qa_questions: tuple  # the forms of an employer-side question
    qa_topic: tuple  # the question must be about visa sponsorship or support
    qa_excluded: tuple  # wording that makes a question the applicant's own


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
        code_cities[code] = (body["region"], frozenset(norm(c) for c in _strings(body, "cities", f"{where} {code}")))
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
    return (
        _patterns(data, "positive", where), _patterns(data, "positive_context", where),
        _patterns(data, "negators", where),
        _patterns(data, "negative", where), tuple(visa_types),
        _patterns(data, "qa_questions", where), _patterns(data, "qa_topic", where),
        _patterns(data, "qa_excluded", where),
    )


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


def _segment_hits(segment: str, rules: Rules) -> tuple[set[str], set[str]]:
    """Regions named by one place, and the candidate regions of any ambiguous
    name. An explicit name or abbreviation beats a bare city, except that
    "<city>, <code>" with a city listed for that country code (code_cities in
    regions.yaml) is that country: "Toronto, CA" is Canada, not California."""
    m = _CITY_CODE.fullmatch(segment.strip())
    if m and m.group(2) in rules.code_cities:
        region, cities = rules.code_cities[m.group(2)]
        if norm(m.group(1)) in cities:
            return {region}, set()
    strong: set[str] = set()
    weak: set[str] = set()
    ambiguous: set[str] = set()
    for m in rules.term_re.finditer(norm(segment)):
        region, kind = rules.terms[m.group(0)]
        if kind == _STRONG:
            strong.add(region)
        elif kind == _WEAK:
            weak.add(region)
        else:
            ambiguous |= set(region)
    for m in rules.abbreviation_re.finditer(segment):
        strong.add(rules.abbreviations[m.group(1)])
    if strong:
        return strong, set()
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

# (1) The provider's own value: the Ashby and Lever adapters write it as the
# line "Workplace type: <value>." at the head of the description.
_PROVIDER = re.compile(r"\bworkplace type: (remote|hybrid|on-?site)\.")
_PROVIDER_VALUE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite"}

# (2) Words in the location.
_LOCATION_WORDS = {
    "remote": re.compile(r"\bremote\b|\btelecommut|\bwork from home\b"),
    "hybrid": re.compile(r"\bhybrid\b"),
    "onsite": re.compile(r"\bon-?site\b|\bon site\b|\bin-?office\b|\bin office\b|\bin-person\b"),
}
_WORLDWIDE = re.compile(r"\bworldwide\b|\bworld-wide\b|\bglobal\b|\banywhere\b(?! in)")
_WORLDWIDE_TEXT = re.compile(r"\bremote (?:anywhere|worldwide)\b(?! in)|\bwork from anywhere\b(?! in)")

# (3) A clear statement in the description about this role's arrangement.
# A bare word decides nothing: "remote monitoring", "hybrid cloud", "on-site
# visits to customers", "in-person office hubs" say nothing about the role.
_ROLE = r"(?:this|the) (?:role|position|job|opportunity) is (?:an? )?"
_FEW = r"(?:[1-4]|one|two|three|four)(?:\s*(?:-|to|or)\s*(?:[1-4]|two|three|four))?"
_WEEK = r"days? (?:a|per|each|every) week"
_OFFICE = r"(?:office|on-?site|in-person|in person|lab|clinic|headquarters)"


def _days_near_office(count: str) -> str:
    """`count` days a week within a few words of an office word, either way round."""
    return (rf"\b{count} {_WEEK}\b[^.;]{{0,40}}\b{_OFFICE}\b|\b{_OFFICE}\b[^.;]{{0,40}}\b{count} {_WEEK}\b"
            rf"|\b{count} days? (?:in|at) (?:the |our )?office\b")


_STATEMENTS = {
    "remote": re.compile(
        rf"\b{_ROLE}(?:fully |100% )?remote\b|\bfully remote\b|\b100% remote\b|\bremote (?:position|role|job)\b"
    ),
    "hybrid": re.compile(
        rf"\b{_ROLE}hybrid\b|\bhybrid (?:work |working )?(?:schedule|arrangement)\b|{_days_near_office(_FEW)}"
        r"|\b(?:this is a|a full-time,?) hybrid position\b|\bin this hybrid role\b"
    ),
    "onsite": re.compile(
        rf"\b{_ROLE}(?:fully |100% )?(?:on-?site|on site|in-?office|in office|in-person|in person)\b"
        r"|\b(?:fully|100%) (?:on-?site|in-?office|in-person)\b|\b(?:on-?site|in-office|in-person) (?:role|position|job)\b"
        rf"|\bdaily (?:on-?site|in-office|in-person) work\b|{_days_near_office('(?:5|five)')}"
    ),
}
_DENIED_BEFORE = re.compile(r"(?:\bnot|n't|\bnon)[\s-](?:\w+\s){0,2}$")


def _stated(pattern: re.Pattern, body: str) -> bool:
    """A match not preceded by a negation ("this is not a fully remote role")."""
    return any(not _DENIED_BEFORE.search(body[max(0, m.start() - 20):m.start()]) for m in pattern.finditer(body))


def classify_remote(location_raw: str, text: str) -> str:
    """onsite | hybrid | remote | remote_global | unknown, from explicit wording only.
    Strongest first: the provider's workplace type, then the words of the
    location, then a clear statement about the role in the text. The first
    that decides wins; a location or text that names two arrangements gives
    "unknown" ("Boston - Hybrid; United States - Remote" is not ours to pick)."""
    loc, body = norm(location_raw), norm(text)
    provided = _PROVIDER.search(body)
    in_location = {kind for kind, p in _LOCATION_WORDS.items() if p.search(loc)}
    if provided:
        kinds = {_PROVIDER_VALUE[provided.group(1)]}
    elif in_location:
        kinds = in_location
    else:
        kinds = {kind for kind, p in _STATEMENTS.items() if _stated(p, body)}
    if len(kinds) != 1:
        return "unknown"
    (kind,) = kinds
    # A location that says where the remote work is ("Remote - US") is not
    # overruled by worldwide wording in the text.
    worldwide = _WORLDWIDE.search(loc) or (not in_location and _WORLDWIDE_TEXT.search(body))
    return "remote_global" if kind == "remote" and worldwide else kind


# ------------------------------------------------------------ sponsorship

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_BREAKS = re.compile(r"\n|[•◦▪●■‣∙]")  # a line (block, list item) or a bullet starts a new sentence
_LEAD = re.compile(r"^[\s\-–—*•◦▪●■‣∙]+")


@dataclass(frozen=True)
class _Sentence:
    text: str  # normalised: casefolded, single spaces, straight apostrophes
    question: bool
    runs_on: bool  # the next sentence continues this one (a line broken mid-sentence, or a colon over a list)


def _sentences(text: str) -> list[_Sentence]:
    """The raw text cut into sentences before it is normalised, so a newline
    still separates two list items."""
    pieces = []
    for line in _BREAKS.split(unicodedata.normalize("NFC", text)):
        for piece in _SENTENCE_END.split(line):
            piece = _LEAD.sub("", piece).strip()
            if piece:
                pieces.append(piece)
    out = []
    for n, piece in enumerate(pieces):
        after = pieces[n + 1] if n + 1 < len(pieces) else ""
        runs_on = piece.endswith(":") or (not re.search(r"[.!?;]$", piece) and (after[:1].islower() or after[:1] == "("))
        out.append(_Sentence(
            text=norm(piece).replace("\u2019", "'"),
            question=piece.rstrip(")\"' ").endswith("?"),
            runs_on=runs_on,
        ))
    return out


def _visa_mentions(text: str, rules: Rules) -> tuple[str, ...]:
    text = unicodedata.normalize("NFC", text)
    return tuple(name for name, pattern in rules.visa_types if pattern.search(text))


# A question and the answer that directly follows it, on the same line or the
# next, in a question-and-answer list. `tail` is the rest of the answer's line;
# `next` is the line after it, to see whether the answer was one of a list of
# options ("Yes" and "No" on two lines).
_QA = re.compile(
    r"([^.?!\n]{1,120})\?[ \t]*\n?[ \t]*[-–•*:]?[ \t]*(yes|no)\b(?P<tail>[^\n]*)(?=(?P<next>\n[^\n]*)?)"
)
_QA_LEAD = re.compile(r"^[\s\-–•*:]+|^q:\s*")
_BARE_ANSWER = re.compile(r"[ \t]*(?:[.!;)]|$)")
_REMARK = re.compile(r"[ \t]*[,–—-]")
_HEDGE = re.compile(r"\b(?:but|unless|except|only|however|may|might|some|case)\b")
_OPTION = re.compile(r"\n[ \t]*[-–•*]?[ \t]*(?:yes|no)\b")


def _answered_questions(text: str, rules: Rules) -> set[str]:
    """The answers ("yes" / "no") given to employer-side questions about visa
    sponsorship or support ("Do you offer visa support? Yes."). Any other
    question ("Do you need sponsorship?"), one with a negator, or an answer
    that is one of several options is skipped. "Yes" must stand alone; "No"
    may carry an unhedged remark ("No, not at this time.")."""
    body = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    answers = set()
    for m in _QA.finditer(body):
        question = _QA_LEAD.sub("", m.group(1).strip())
        if not (any(p.search(question) for p in rules.qa_questions)
                and any(p.search(question) for p in rules.qa_topic)
                and not any(p.search(question) for p in rules.qa_excluded)
                and not any(p.search(question) for p in rules.negators)):
            continue
        answer, tail = m.group(2), m.group("tail")
        if _OPTION.match(m.group("next") or ""):
            continue
        if not _BARE_ANSWER.match(tail):
            remark = _SENTENCE_END.split(tail, maxsplit=1)[0]
            if answer == "yes" or not _REMARK.match(tail) or _HEDGE.search(remark):
                continue
        answers.add(answer)
    return answers


def _offers(sentences: list[_Sentence], rules: Rules) -> bool:
    """A statement (never a question) that sponsorship is offered, naming visas
    or work authorisation, with no negator in it or in its continuation."""
    for n, s in enumerate(sentences):
        if s.question or not any(p.search(s.text) for p in rules.positive):
            continue
        if not any(c.search(s.text) for c in rules.positive_context):
            continue
        scope = s.text + (f" {sentences[n + 1].text}" if s.runs_on and n + 1 < len(sentences) else "")
        if not any(neg.search(scope) for neg in rules.negators):
            return True
    return False


def classify_sponsorship(text: str, rules: Rules) -> tuple[str, tuple[str, ...]]:
    """(yes|no|unknown, visa_mentions). "yes" needs an explicit statement in a
    sentence (a list item is one) with no negating word, or an employer-side
    question about visa sponsorship answered Yes; an explicit denial anywhere
    in the text (or such a question answered No) gives "no"; both, or
    neither, give "unknown"."""
    mentions = _visa_mentions(text, rules)
    body = norm(text).replace("\u2019", "'")
    denied = any(p.search(body) for p in rules.negative)
    offered = _offers(_sentences(text), rules)
    answers = _answered_questions(text, rules)
    offered = offered or "yes" in answers
    denied = denied or "no" in answers
    if offered and not denied:
        return "yes", mentions
    if denied and not offered:
        return "no", mentions
    return "unknown", mentions


# ------------------------------------------------------------------- paid

_UNPAID = re.compile(
    r"\bunpaid (?:internship|intern|position|role|volunteer|opportunity|externship|work|placement|traineeship)"
    r"|\bvolunteer (?:position|role|opportunity|basis)"
    r"|\bwithout (?:any )?(?:monetary )?compensation"
    r"|\bno (?:monetary )?compensation\b"
    r"|\buncompensated (?:position|role|internship)"
    r"|무급|자원봉사"
)
# A currency sign or code beside a figure. A figure followed by a magnitude
# ("$50 million") is funding or revenue, not pay.
_AMOUNT = re.compile(
    r"(?:[$£€₩]|\b(?:usd|cad|gbp|eur|krw)\b)\s?\d[\d,.]*(?!\d|[\d,.]*\s?(?:million|billion|trillion|[mb]\b))"
    r"|\d[\d,.]*\s?(?:usd|cad|gbp|eur|krw)\b"
    r"|\d[\d,.]*\s?(?:만원|원)"
)


# Pay wording that must share a sentence with the amount, so a registration fee
# or a relocation bonus is not mistaken for pay. A weak word only names a
# period or an act of paying, so a price beside it ("costs $99/year", "our
# customers pay $20/month") cancels it; a strong word names pay itself.
_STRONG_PAY = re.compile(r"\bsalary\b|\bwages?\b|\bcompensation\b|\bstipend\b|\bhourly\b|연봉|급여|시급|월급")
_WEAK_PAY = re.compile(
    r"\bpay\b|\bpays\b|\b(?:per|an) hour\b|\b(?:per|a) year\b|\bper annum\b|\bannual(?:ly)?\b"
    r"|/\s?(?:hr|hour|yr|year|annum)\b"
)
_PRICE = re.compile(
    r"\b(?:costs?|price|pricing|fees?|tuition|subscriptions?|customers?|revenue|raised|funding|donations?|budget)\b"
)


# A heading that names pay ("Base salary range", "The salary range for Boston,
# MA:") is read together with the line under it, where the amount usually
# stands. A heading is short, or ends with a colon.
_PAY_HEADING = re.compile(rf"{_STRONG_PAY.pattern}|\b(?:pay|hiring) (?:range|rate|scale|band)\b|\bbase pay\b")


def _states_pay(sentence: str) -> bool:
    if not _AMOUNT.search(sentence):
        return False
    return bool(_STRONG_PAY.search(sentence) or (_WEAK_PAY.search(sentence) and not _PRICE.search(sentence)))


def _pay_heading(s: _Sentence) -> bool:
    short = len(s.text.split()) <= 5 and not re.search(r"[.!?;]$", s.text)
    return ((short or s.text.endswith(":"))
            and not _AMOUNT.search(s.text) and bool(_PAY_HEADING.search(s.text)))


def _pay_at(n: int, sentences: list[_Sentence]) -> bool:
    """Sentence n states pay, or is a pay heading over a line with an amount and no price."""
    if _states_pay(sentences[n].text):
        return True
    if n + 1 == len(sentences) or not _pay_heading(sentences[n]):
        return False
    under = sentences[n + 1].text
    return bool(_AMOUNT.search(under)) and not _PRICE.search(under)


def classify_paid(title: str, text: str) -> str:
    """"no" only for wording about the role itself; "yes" only when a currency
    amount shares a sentence (a list item is one; a pay heading counts with
    the line under it) with pay wording and no price; both, or neither, give
    "unknown"."""
    body = norm(f"{title}. {text}")
    unpaid = _UNPAID.search(body)
    sentences = _sentences(f"{title}.\n{text}")
    amount = any(_pay_at(n, sentences) for n in range(len(sentences)))
    if amount and not unpaid:
        return "yes"
    if unpaid and not amount:
        return "no"
    return "unknown"


# ------------------------------------------------------------------- item

def classify_item(item: Item, employer: Employer | None, rules: Rules) -> Item:
    """A labelled copy of `item`. The employer's region is the prior for the
    place; its lottery-exempt flag is copied. Sponsorship and visa wording are
    read for jobs only, and sponsorship stays unknown for Korean postings."""
    prior = employer.region if employer else None
    region, eligible = classify_region(item.location_raw, prior, rules)
    changes = dict(
        region=region,
        eligible_regions=eligible,
        remote=classify_remote(item.location_raw, f"{item.title}. {item.description_text}"),
        paid=classify_paid(item.title, item.description_text),
    )
    if employer:
        changes["h1b_lottery_exempt"] = employer.h1b_lottery_exempt
    if item.kind == "job":
        sponsorship, mentions = classify_sponsorship(item.description_text, rules)
        changes["visa_mentions"] = mentions
        changes["sponsorship"] = "unknown" if region == "KR" else sponsorship
    return replace(item, **changes)
