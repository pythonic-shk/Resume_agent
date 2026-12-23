"""One way of turning text into comparable words, used on both sides of every comparison."""
import re
import unicodedata
from typing import List


class TextNormalizer:
    """Unicode-normalise, lowercase, keep letters and digits only.

    Bullets, pipes, markdown, hyphens and line-wrap hyphenation all disappear, so
    "cost-\\nefficient", "cost-efficient" and "Cost Efficient" give the same words.
    Numbers keep their digits, so a changed year or phone number never matches.
    """

    _WORD = re.compile(r"[^\W_]+")

    def tokens(self, text: str) -> List[str]:
        text = unicodedata.normalize("NFKC", str(text)).casefold()
        return self._WORD.findall(text)
