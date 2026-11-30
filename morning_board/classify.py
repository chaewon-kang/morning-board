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
    positive: tuple
    positive_context: tuple
    negators: tuple
    negative: tuple
    visa_types: tuple  # (name, compiled pattern)
    qa_questions: tuple  # employer-side questions about visa sponsorship or support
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
    return terms, _term_regex(terms), abbreviations, abbreviation_re, _patterns(data, "worldwide", where)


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
        _patterns(data, "qa_questions", where), _patterns(data, "qa_excluded", where),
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


def _segment_hits(segment: str, rules: Rules) -> tuple[set[str], set[str]]:
    """Regions named by one place, and the candidate regions of any ambiguous
    name. An explicit name or abbreviation beats a bare city."""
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

_HYBRID = re.compile(r"\bhybrid\b")
_ONSITE = re.compile(r"\bon-?site\b|\bon site\b|\bin-?office\b|\bin office\b|\bin-person\b")
_REMOTE_PLACE = re.compile(r"\bremote\b|\btelecommut|\bwork from home\b")
_WORLDWIDE = re.compile(r"\bworldwide\b|\bworld-wide\b|\bglobal\b|\banywhere\b(?! in)")
_REMOTE_TEXT = re.compile(
    r"\bfully remote\b|\bremote-first\b|\bremote first\b|\b100% remote\b|\bremote (?:position|role|job)\b"
    r"|\bwork remotely\b|\bwork from home\b"
)


def classify_remote(location_raw: str, text: str) -> str:
    """onsite | hybrid | remote | remote_global | unknown, from explicit wording only."""
    loc, body = norm(location_raw), norm(text)
    both = f"{loc} {body}"
    if _HYBRID.search(both):
        return "hybrid"
    if _REMOTE_PLACE.search(loc):
        return "remote_global" if _WORLDWIDE.search(loc) else "remote"
    onsite, remote = _ONSITE.search(both), _REMOTE_TEXT.search(body)
    if onsite and remote:
        return "unknown"
    if onsite:
        return "onsite"
    if remote:
        return "remote_global" if re.search(r"remote (?:anywhere|worldwide)|work from anywhere", body) else "remote"
    return "unknown"


# ------------------------------------------------------------ sponsorship

_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n")


def _visa_mentions(text: str, rules: Rules) -> tuple[str, ...]:
    text = unicodedata.normalize("NFC", text)
    return tuple(name for name, pattern in rules.visa_types if pattern.search(text))


# A question line and the one-word answer that directly follows it, in a
# question-and-answer list. The question stays on one line; the answer is
# "yes" or "no" and nothing else before the sentence ends ("Yes, but ..." and
# "Yes/No" do not count).
_QA = re.compile(r"([^.?!\n]{1,120})\?[ \t]*\n?[ \t]*[-–:]?[ \t]*(yes|no)[ \t]*(?:[.!;)]|$)", re.MULTILINE)


def _answered_questions(text: str, rules: Rules) -> set[str]:
    """The answers ("yes" / "no") given to explicit employer-side questions about
    visa sponsorship or support. A question the applicant would answer about
    themselves ("Do you need sponsorship?"), or one with a negator, is skipped."""
    body = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    answers = set()
    for m in _QA.finditer(body):
        question = m.group(1)
        if (any(p.search(question) for p in rules.qa_questions)
                and not any(p.search(question) for p in rules.qa_excluded)
                and not any(p.search(question) for p in rules.negators)):
            answers.add(m.group(2))
    return answers


def classify_sponsorship(text: str, rules: Rules) -> tuple[str, tuple[str, ...]]:
    """(yes|no|unknown, visa_mentions). "yes" needs an explicit statement in a
    sentence with no negating word, or an explicit question about visa
    sponsorship answered Yes; an explicit denial (or such a question answered
    No) gives "no"; both, or neither, give "unknown"."""
    mentions = _visa_mentions(text, rules)
    body = norm(text).replace("\u2019", "'")
    denied = any(p.search(body) for p in rules.negative)
    offered = any(
        any(p.search(sentence) for p in rules.positive)
        and any(c.search(sentence) for c in rules.positive_context)
        and not any(n.search(sentence) for n in rules.negators)
        for sentence in _SENTENCE.split(body)
    )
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
# or a relocation bonus is not mistaken for pay.
_PAY_WORD = re.compile(
    r"\bsalary\b|\bpay\b|\bwages?\b|\bcompensation\b|\bstipend\b|\bhourly\b|\bper hour\b"
    r"|\bper year\b|\bper annum\b|\bannual(?:ly)?\b|연봉|급여|시급|월급"
    r"|\bpays\b|/\s?(?:hr|hour|yr|year|annum)\b"
)


def classify_paid(title: str, text: str) -> str:
    """"no" only for wording about the role itself; "yes" only when a currency
    amount shares a sentence with pay wording; both, or neither, give "unknown"."""
    body = norm(f"{title}. {text}")
    unpaid = _UNPAID.search(body)
    amount = any(_AMOUNT.search(s) and _PAY_WORD.search(s) for s in _SENTENCE.split(body))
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
