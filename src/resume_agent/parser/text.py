"""Small text helpers shared by every part of the parser."""
import re


def compact(text: str) -> str:
    """Letters only, so "W O R K  H I S T O R Y", "W ORK H ISTORY" (small caps)
    and "Work History:" all compare equal."""
    text = re.sub(r"\(.*?\)|\band\b", " ", text.lower())
    return re.sub(r"[^a-z]", "", text)


class Text(str):
    """A section line that remembers where it came from: (page, block, line, bbox)."""

    def __new__(cls, value, refs=()):
        obj = super().__new__(cls, value)
        obj.refs = list(refs)
        return obj


def refs_of_text(value) -> list:
    return getattr(value, "refs", [])
