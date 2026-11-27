"""Small text helpers shared by every stage."""

import re
import unicodedata

from selectolax.lexbor import LexborHTMLParser as HTMLParser

_BLOCK_TAG = re.compile(
    r"</?(?:p|div|br|li|ul|ol|h[1-6]|tr|td|th|table|section|article|header|footer|blockquote|pre|hr)\b[^>]*>",
    re.IGNORECASE,
)
_SPACES = re.compile(r"\s+")


def norm(s: str) -> str:
    """NFC, casefolded, whitespace collapsed."""
    return _SPACES.sub(" ", unicodedata.normalize("NFC", s).casefold()).strip()


def html_to_text(html: str) -> str:
    """Plain text from HTML: entities unescaped, scripts and styles dropped,
    one space between blocks. Markup that arrives entity-escaped stays text."""
    tree = HTMLParser(_BLOCK_TAG.sub(" ", html))
    for node in tree.css("script, style"):
        node.decompose()
    text = tree.body.text(separator="") if tree.body else ""
    return _SPACES.sub(" ", unicodedata.normalize("NFC", text)).strip()
