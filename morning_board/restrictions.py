"""Narrow, independent opt-in exclusions. A false flag means no clear restriction was found."""

import re
import unicodedata

_COUNTRY = r"(?:us|united states(?: of america)?|american|canadian|british|uk)"
_CITIZEN = rf"(?:{_COUNTRY} )?citizens?"
_ROLE = r"(?:this|the) (?:role|position|job|opportunity)"
_CITIZENSHIP = re.compile(
    rf"\b(?:{_CITIZEN}[- ]only|only {_CITIZEN} (?:may apply|can apply|will be considered)"
    rf"|must be (?:an? )?{_CITIZEN}|{_ROLE} requires (?:{_COUNTRY} )?citizenship"
    rf"|(?:{_COUNTRY} )?citizenship(?: is|:)? (?:required|mandatory)"
    rf"|must (?:have|hold) {_COUNTRY} citizenship|must be (?:an? )?citizen of the {_COUNTRY}"
    rf"|(?:미국 |캐나다 |영국 )?시민권(?: 필수|자만(?: 지원 가능)?))"
    rf"(?: for {_ROLE})?$"
)
_SPONSORSHIP = r"(?:(?:employment |work )?visa |immigration |employment )?sponsorship"
_DENIAL = re.compile(
    rf"\b(?:no {_SPONSORSHIP}(?: (?:is )?(?:available|provided|offered))?"
    rf"|{_SPONSORSHIP}(?:: ?no| (?:is )?unavailable| (?:is |will )?not (?:be )?(?:available|offered|provided|supported))"
    rf"|{_ROLE} (?:is not eligible for|does not (?:offer|provide)) {_SPONSORSHIP}"
    rf"|(?:cannot|can't|do not|don't|does not|will not|won't|unable to|not able to) "
    rf"(?:(?:offer|provide|support) {_SPONSORSHIP}|sponsor (?:work |employment )?visas?(?: or permits)?"
    rf"|sponsor (?:current or future )?work authorization)"
    rf"|must (?:not require|not need) {_SPONSORSHIP}"
    rf"|must be (?:legally )?authorized to work(?: in (?:the )?{_COUNTRY})? without (?:requiring )?{_SPONSORSHIP}"
    rf"|only (?:considering|accepting) (?:candidates|applicants) who (?:[\w-]+ ){{0,16}}"
    r"do not (?:now or in the future )?require sponsorship for employment visa status"
    rf"|비자 (?:스폰서십|스폰서쉽|지원) 불가)"
    rf"(?: of any kind)?(?: for {_ROLE}| in (?:canada|the us|the uk|the united states))?"
    r"(?:,? (?:at this time|now or in the future))?$"
)
# A restriction limited to a subgroup, an exception, or an offer elsewhere in
# the same posting can change the meaning. Leave such cases for the reader.
_CONDITIONAL = re.compile(r"\b(?:if|unless|except|some|certain|may not|might not|not limited to|not restricted to|not necessarily|cannot confirm|cannot guarantee)\b")
_EXCEPTION = re.compile(r"^(?:exceptions? (?:may|can|are)|except for|unless|or (?:a |an )?(?:permanent|legal|lawful|green))\b")
_OFFER = re.compile(
    r"\b(?:(?<!no )visa sponsorship(?:: ?yes| (?:is |may be )?(?:available|offered|provided))"
    r"|we (?:can |will )?(?:(?:provide|offer) visa sponsorship|sponsor (?:[\w-]+ )?visas?))\b"
    r"|비자 (?:스폰서십|지원) 가능"
)
_ALTERNATIVE = re.compile(
    rf"\b(?:permanent residen(?:ts?|cy)|green ?card holders?|citizenship (?:is )?not required"
    rf"|(?:non[- ]|not )(?:{_COUNTRY} )?citizens?|citizenship preferred)\b"
)
_BREAK = re.compile(r"[.!;•\n]+|\s+[-–—|]\s+")


def job_restrictions(title: str, description: str) -> tuple[bool, bool]:
    """Return (citizenship required, sponsorship unavailable) before quote truncation."""
    text = unicodedata.normalize("NFC", title + "\n" + description).casefold().replace("’", "'")
    text = re.sub(r"\bu\.s\.(?:a\.)?", "us", text)
    text = re.sub(r"\bu\.k\.", "uk", text)
    text = re.sub(r"[^\S\n]+", " ", text.replace("e.g.", "eg"))
    citizens = denied = False
    clauses = [part.strip(" ()-•") for part in _BREAK.split(text) if part.strip()]
    for index, clause in enumerate(clauses):
        if index + 1 < len(clauses) and _EXCEPTION.match(clauses[index + 1]):
            continue
        # A list of examples after a blanket denial does not narrow it.
        statement = clause.partition(", including but not limited to")[0]
        if not statement or "?" in clause or _CONDITIONAL.search(statement):
            continue
        # Paired restrictions can share a line ("US citizens only, no visa sponsorship").
        # Don't split arbitrary lists, which might include acceptable alternatives.
        denial = _DENIAL.search(statement.partition(" (eg ")[0])
        citizenship = _CITIZENSHIP.search(statement)
        if denial:
            denied = True
            citizenship = citizenship or _CITIZENSHIP.search(statement[:denial.start()].rstrip(", "))
        if citizenship:
            citizens = True
            denied |= bool(_DENIAL.search(statement[:citizenship.start()].rstrip(", ")))
    return citizens and not _ALTERNATIVE.search(text), denied and not _OFFER.search(text)
