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
    code_cities: dict  # two-letter code -> (region, cities of that country, cities that could be either)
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
        either = body.get("either", [])
        if either:
            either = _strings(body, "either", f"{where} {code}")
        code_cities[code] = (
            body["region"],
            frozenset(norm(c) for c in _strings(body, "cities", f"{where} {code}")),
            frozenset(norm(c) for c in either),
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
    return (
        _patterns(data, "positive", where), _patterns(data, "positive_context", where),
        _patterns(data, "negators", where),
        _patterns(data, "negative", where), tuple(visa_types),
        _patterns(data, "qa_questions", where, flags=0), _patterns(data, "qa_topic", where),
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
_ARRANGEMENT_LEAD = re.compile(r"^(?:remote|hybrid|on-?site)\s*[-–—:]\s*", re.IGNORECASE)


def _segment_hits(segment: str, rules: Rules) -> tuple[set[str], set[str]]:
    """Regions named by one place, and the candidate regions of any ambiguous
    name. An explicit name or abbreviation beats a bare city, except that
    "<city>, <code>" with a city listed for that country code (code_cities in
    regions.yaml) is that country: "Toronto, CA" is Canada, not California.
    A city listed under `either` could be the country or the state, so it names
    both ("London, CA"). A leading "Remote - " or "Hybrid - " is set aside first."""
    m = _CITY_CODE.fullmatch(_ARRANGEMENT_LEAD.sub("", segment.strip()))
    if m and m.group(2) in rules.code_cities:
        region, cities, either = rules.code_cities[m.group(2)]
        city = norm(m.group(1))
        if city in cities:
            return {region}, set()
        if city in either:
            return {region, rules.abbreviations[m.group(2)]}, set()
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


# --------------------------------------------------------------- sentences

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_BREAKS = re.compile(r"\n|[•◦▪●■‣∙]")  # a line (block, list item) or a bullet starts a new line
_LEAD = re.compile(r"^[\s\-–—*•◦▪●■‣∙]+")


@dataclass(frozen=True)
class _Sentence:
    text: str  # normalised: casefolded, single spaces, straight apostrophes
    raw: str  # as written, leading bullet marks removed
    line: int  # index of the non-empty line it stands on
    question: bool


def _lines(text: str) -> list[str]:
    """The non-empty lines of the raw text, bullet marks removed. A bullet
    character inside a line starts a new line too."""
    lines = (_LEAD.sub("", line).strip() for line in _BREAKS.split(unicodedata.normalize("NFC", text)))
    return [line for line in lines if line]


def _sentences(text: str) -> list[_Sentence]:
    """The raw text cut into sentences before it is normalised, so a newline
    still separates two list items."""
    out = []
    for n, line in enumerate(_lines(text)):
        for piece in _SENTENCE_END.split(line):
            piece = _LEAD.sub("", piece).strip()
            if piece:
                out.append(_Sentence(
                    text=norm(piece).replace("’", "'"),
                    raw=piece,
                    line=n,
                    question=piece.rstrip(")\"' ").endswith("?"),
                ))
    return out


def _with_what_follows(sentences: list[_Sentence], n: int) -> str:
    """Sentence n, the next sentence, and the whole of the next line: where a
    limit on a statement is written ("Visa sponsorship is available" / "Only
    for senior roles")."""
    s = sentences[n]
    parts = [s.text]
    if n + 1 < len(sentences):
        parts.append(sentences[n + 1].text)
    parts += [t.text for t in sentences if t.line == s.line + 1]
    return " ".join(parts)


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

# (3) A clear statement, in one sentence that is not a question, about this
# role's arrangement. A bare word decides nothing: "remote monitoring",
# "hybrid cloud", "our clinic is open 5 days a week" say nothing about the role.
_ROLE = r"(?:this|the) (?:role|position|job|opportunity) is (?:an? )?"
_FEW = r"(?:[1-4]|one|two|three|four)(?:\s*(?:-|to|or)\s*(?:[1-4]|two|three|four))?"
_IN_OFFICE = re.compile(r"\bin the office\b|\bin[- ]office\b|\bon-?site\b|\bin person\b")
_WORK_WORD = re.compile(r"\bwork\b|\bworking\b|\brequir(?:e|es|ed)\b|\bexpected\b|\byou will\b|\byou'll\b|\bteam\b")
# "fully remote" or "100% remote" counts only when it is not describing a
# noun ("100% remote patient monitoring"): it ends the sentence or is followed
# by a word about the role or a preposition.
_FULLY_REMOTE = re.compile(
    r"\b(?:fully|100%) remote\b(?=\s*(?:$|[.,;:!)]|(?:role|position|job|work|working|team|within|in|from|across"
    r"|for|and|with|at|anywhere|basis)\b))"
)
_ABOUT_ROLE = re.compile(r"\b(?:role|position|job|work|team)\b")
_REMOTE_DENIED = re.compile(r"\bnot (?:fully |100% )?remote\b|\bno remote\b|\bremote\b.*\bnot (?:available|possible|offered)\b")
_STATEMENTS = {
    "remote": re.compile(rf"\b{_ROLE}(?:fully |100% )?remote\b(?!-)|\bremote (?:position|role|job)\b"),
    "hybrid": re.compile(
        rf"\b{_ROLE}hybrid\b|\bhybrid (?:work |working )?(?:schedule|arrangement)\b"
        rf"|\b{_FEW} days? (?:in|at) (?:the |our )?office\b"
        r"|\b(?:this is a|a full-time,?) hybrid position\b|\bin this hybrid role\b"
    ),
    "onsite": re.compile(
        rf"\b{_ROLE}(?:fully |100% )?(?:on-?site|on site|in-?office|in office|in-person|in person)\b"
        r"|\b(?:fully|100%) (?:on-?site|in-?office|in-person)\b|\b(?:on-?site|in-office|in-person) (?:role|position|job)\b"
        r"|\bdaily (?:on-?site|in-office|in-person) work\b"
    ),
}
_DAYS_A_WEEK = re.compile(rf"\b({_FEW}|5|five) days? (?:a|per|each|every) week\b")
_DENIED_BEFORE = re.compile(r"(?:\bnot|n't|\bnon)[\s-](?:\w+\s){0,2}$")


def _stated(pattern: re.Pattern, sentence: str) -> bool:
    """A match not preceded by a negation ("this is not a fully remote role")."""
    return any(not _DENIED_BEFORE.search(sentence[max(0, m.start() - 20):m.start()])
               for m in pattern.finditer(sentence))


def _arrangements(sentence: str) -> set[str]:
    """What one sentence clearly says about the role's arrangement."""
    found = {kind for kind, p in _STATEMENTS.items() if _stated(p, sentence)}
    if _ABOUT_ROLE.search(sentence) and _stated(_FULLY_REMOTE, sentence):
        found.add("remote")
    days = _DAYS_A_WEEK.search(sentence)
    if days and _IN_OFFICE.search(sentence) and _WORK_WORD.search(sentence):
        found.add("onsite" if days.group(1) in ("5", "five") else "hybrid")
    if days and days.group(1) not in ("5", "five"):
        found.discard("onsite")  # "onsite up to 3 days per week" is not an on-site role
    if "remote" in found and _REMOTE_DENIED.search(sentence):
        found.discard("remote")
    return found


def classify_remote(location_raw: str, text: str) -> str:
    """onsite | hybrid | remote | remote_global | unknown, from explicit wording only.
    Strongest first: the provider's workplace type, then the words of the
    location, then a clear statement about the role in a sentence of the text
    that is not a question. When the provider and the location name different
    arrangements, or a location or text names two, the value is "unknown"."""
    loc, body = norm(location_raw), norm(text)
    provided = _PROVIDER.search(body)
    in_location = {kind for kind, p in _LOCATION_WORDS.items() if p.search(loc)}
    if provided:
        kinds = {_PROVIDER_VALUE[provided.group(1)]}
        if in_location and in_location != kinds:
            return "unknown"  # "Remote, USA" and a provider that says Hybrid: not ours to pick
    elif in_location:
        kinds = in_location
    else:
        kinds = set()
        for s in _sentences(text):
            if not s.question:
                kinds |= _arrangements(s.text)
    if len(kinds) != 1:
        return "unknown"
    (kind,) = kinds
    # A location that says where the remote work is ("Remote - US") is not
    # overruled by worldwide wording in the text.
    worldwide = _WORLDWIDE.search(loc) or (not in_location and _WORLDWIDE_TEXT.search(body))
    return "remote_global" if kind == "remote" and worldwide else kind


# ------------------------------------------------------------ sponsorship

def _visa_mentions(text: str, rules: Rules) -> tuple[str, ...]:
    text = unicodedata.normalize("NFC", text)
    return tuple(name for name, pattern in rules.visa_types if pattern.search(text))


_QUESTION = re.compile(r"([^.?!]*)\?")
_QA_LEAD = re.compile(r"^[\s\-–•*:]+|^(?i:q):\s*")
_ANSWER = re.compile(r"[\s\-–•*:]*(yes|no)\b(.*)$", re.IGNORECASE)
_OPTION_LINE = re.compile(r"(?:yes|no|maybe|n/?a)\W*", re.IGNORECASE)
_MORE_OPTIONS = re.compile(r"\s*(?:or\b|/|,)", re.IGNORECASE)
_BARE_ANSWER = re.compile(r"\s*[.!]?\s*$")
_REMARK = re.compile(r"\s*[,–—-]")
_HEDGE = re.compile(r"\b(?:but|unless|except|only|however|may|might|some|case)\b")


def _limited(text: str, rules: Rules) -> bool:
    return any(p.search(text) for p in rules.negators)


def _answers(text: str, rules: Rules) -> tuple[bool, bool, bool]:
    """(offered, hedged, denied) from questions answered in a question-and-answer
    list. An offer needs an employer-side question in the one shape of
    qa_questions and a bare "Yes" directly after it (same line, or the next
    non-empty line). The Yes is ignored when it is one of a list of options,
    and hedged when what follows it limits it. A "No" to a question about visa
    sponsorship or support, put from the employer's side, is a denial."""
    offered = hedged = denied = False
    lines = _lines(text)
    for i, line in enumerate(lines):
        for q in _QUESTION.finditer(line):
            question = _QA_LEAD.sub("", q.group(1).strip()).replace("’", "'")
            rest, at = line[q.end():].strip(), i
            if not rest and i + 1 < len(lines):
                rest, at = lines[i + 1], i + 1
            answer = _ANSWER.match(rest)
            if not answer:
                continue
            word, tail = answer.group(1).lower(), answer.group(2)
            after = lines[at + 1:at + 3]
            if any(_OPTION_LINE.fullmatch(line_after) for line_after in after):
                continue  # "Yes" / "No" offered as choices, not an answer
            if word == "yes":
                if not any(p.search(question) for p in rules.qa_questions):
                    continue
                if _MORE_OPTIONS.match(tail):
                    continue  # "Yes or No", "Yes / No", "Yes, for senior roles"
                if _limited(f"{tail} {after[0] if after else ''}", rules):
                    hedged = True
                else:
                    offered = True
            else:
                casefolded = question.casefold()
                if (any(p.search(casefolded) for p in rules.qa_topic)
                        and not any(p.search(casefolded) for p in rules.qa_excluded)
                        and not _limited(casefolded, rules)
                        and (_BARE_ANSWER.match(tail) or (_REMARK.match(tail) and not _HEDGE.search(
                            _SENTENCE_END.split(tail.casefold(), maxsplit=1)[0])))):
                    denied = True
    return offered, hedged, denied


def _statements(sentences: list[_Sentence], rules: Rules) -> tuple[bool, bool]:
    """(offered, hedged). A statement (never a question) that sponsorship is
    offered, naming visas or work authorisation. One with a negator in its own
    sentence is not an offer; one whose next sentence or next line limits it
    ("Only for senior roles", "Not for contractors") is hedged."""
    offered = hedged = False
    for n, s in enumerate(sentences):
        if s.question or not any(p.search(s.text) for p in rules.positive):
            continue
        if not any(c.search(s.text) for c in rules.positive_context) or _limited(s.text, rules):
            continue
        if _limited(_with_what_follows(sentences, n), rules):
            hedged = True
        else:
            offered = True
    return offered, hedged


def classify_sponsorship(text: str, rules: Rules) -> tuple[str, tuple[str, ...]]:
    """(yes|no|unknown, visa_mentions). "yes" needs a plain statement or an
    employer-side question answered Yes, with no limit on it; any offer that is
    limited gives "unknown". An explicit denial anywhere in the text, or an
    employer-side question about visa sponsorship answered No, gives "no";
    both, or neither, give "unknown"."""
    mentions = _visa_mentions(text, rules)
    body = norm(text).replace("’", "'")
    stated, stated_hedged = _statements(_sentences(text), rules)
    answered, answer_hedged, answered_no = _answers(text, rules)
    if stated_hedged or answer_hedged:
        return "unknown", mentions
    offered = stated or answered
    denied = answered_no or any(p.search(body) for p in rules.negative)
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

# Pay wording must share a sentence with the amount. A strong word names pay
# itself; a weak word only names a period or an act of paying. Benefit and
# price words cancel weak wording in their sentence ("a $500 wellness
# allowance once a year", "costs $99/year"), and cancel a strong word too
# unless the sentence gives a pay range ("Salary plus a $5,000 bonus").
_STRONG_PAY = re.compile(r"\bsalary\b|\bwages?\b|\bcompensation\b|\bstipend\b|\bhourly rate\b|연봉|급여|시급|월급")
_PERIOD = (r"\b(?:per|an) hour\b|\bhourly\b|\b(?:per|a) year\b|\bper annum\b|\bannual(?:ly)?\b|\b(?:per|a) month\b"
           r"|/\s?(?:hr|hour|yr|year|annum|month)\b")
_WEAK_PAY = re.compile(rf"\bpay\b|\bpays\b|{_PERIOD}")
_BENEFIT = re.compile(
    r"\b(?:allowances?|bonus(?:es)?|budgets?|gifts?|referrals?|reimburse\w*|credits?|discounts?|sav(?:e|es|ing|ings)"
    r"|memberships?|donat\w*|offsites?|wellness|equity"
    r"|costs?|price|pricing|fees?|tuition|subscriptions?|customers?|revenue|raised|funding)\b"
)
# Two amounts joined by a dash or "to"; the second may drop the currency sign
# ("$150,000 - 185,000").
_RANGE = re.compile(rf"(?:{_AMOUNT.pattern})[^\n]{{0,20}}?(?:-|–|—|to)\s*(?:{_AMOUNT.pattern}|\d[\d,.]*\d)")
# The one heading that is read with the line under it: a line that is only a
# pay heading, over a line with a range or an amount with a period.
_PAY_HEADING = re.compile(r"(?:(?:base )?salary|pay|compensation|hourly rate)(?: range)?:?|hiring range:?")
_HEADED_PERIOD = re.compile(_PERIOD)


def _states_pay(sentence: str) -> bool:
    if not _AMOUNT.search(sentence):
        return False
    if _STRONG_PAY.search(sentence):
        return not _BENEFIT.search(sentence) or bool(_RANGE.search(sentence))
    return bool(_WEAK_PAY.search(sentence)) and not _BENEFIT.search(sentence)


def _headed_pay(lines: list[str]) -> bool:
    for heading, under in zip(lines, lines[1:]):
        heading, under = norm(heading), norm(under)
        if not _PAY_HEADING.fullmatch(heading):
            continue
        if _BENEFIT.search(under) or not _AMOUNT.search(under):
            continue
        if _RANGE.search(under) or _HEADED_PERIOD.search(under):
            return True
    return False


def classify_paid(title: str, text: str) -> str:
    """"no" only for wording about the role itself; "yes" only when a currency
    amount shares a sentence (a list item is one) with pay wording and no
    benefit or price word, or stands under a bare pay heading as a range or
    with its period; both, or neither, give "unknown"."""
    body = norm(f"{title}. {text}")
    unpaid = _UNPAID.search(body)
    whole = f"{title}.\n{text}"
    amount = any(_states_pay(s.text) for s in _sentences(whole)) or _headed_pay(_lines(whole))
    if amount and not unpaid:
        return "yes"
    if unpaid and not amount:
        return "no"
    return "unknown"


# ------------------------------------------------------------------- item

def classify_item(item: Item, employer: Employer | None, rules: Rules, *, prior: str | None = None) -> Item:
    """A labelled copy of `item`. The employer's region is the prior for the
    place; its lottery-exempt flag is copied. With no employer, `prior` (an
    employer's own feed region) is the prior; with neither there is none, so
    a posting without a place stays UNKNOWN. Sponsorship and visa wording are
    read for jobs only, and sponsorship stays unknown for Korean postings."""
    prior = employer.region if employer else prior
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
