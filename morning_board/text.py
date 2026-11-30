"""Small text helpers shared by every stage."""

import re
import unicodedata

from selectolax.lexbor import LexborHTMLParser as HTMLParser

_BLOCK_TAG = re.compile(
    r"</?(?:p|div|br|li|ul|ol|h[1-6]|tr|td|th|table|section|article|header|footer|blockquote|pre|hr)\b[^>]*>",
    re.IGNORECASE,
)
_SPACES = re.compile(r"\s+")


_SURROGATE = re.compile("[\ud800-\udfff]")


def clean(s: str) -> str:
    """The text with each unpaired surrogate (half of an emoji, cut) replaced
    by U+FFFD, and a pair written as two halves joined into its character. A
    lone surrogate cannot be written as UTF-8, so one would stop the export."""
    if not _SURROGATE.search(s):
        return s
    return s.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def norm(s: str) -> str:
    """NFC, casefolded, whitespace collapsed."""
    return _SPACES.sub(" ", unicodedata.normalize("NFC", s).casefold()).strip()


_LEFTOVER = re.compile(r"<[a-zA-Z/!]|&(?:#\d+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);")
_BREAK = ""  # a private-use character marks a block boundary while whitespace is collapsed


def _strip_once(html: str) -> str:
    tree = HTMLParser(_BLOCK_TAG.sub(_BREAK, html))
    for node in tree.css("script, style"):
        node.decompose()
    text = tree.body.text(separator="") if tree.body else ""
    text = _SPACES.sub(" ", unicodedata.normalize("NFC", text))
    lines = (line.strip() for line in text.split(_BREAK))
    return "\n".join(line for line in lines if line)


def html_to_text(html: str) -> str:
    """Plain text from HTML: entities unescaped, tags and script/style content
    dropped, one line per block (paragraph, list item, line break), single
    spaces inside a line. Some APIs (Greenhouse) send their HTML
    entity-escaped; if markup or entities survive the first pass the text is
    run through once more (never more than twice), keeping the first pass's
    line breaks. Plain text with a lone '<' or '&' comes through unchanged.
    A broken character is cleaned out first (`clean`)."""
    text = _strip_once(clean(html))
    if _LEFTOVER.search(text):
        text = _strip_once(text.replace("\n", "<br>"))
    return text


# The line an adapter writes, last in the text, for the employer's own pay field.
PAY_FIELD = "Pay (from the employer's pay field): "
