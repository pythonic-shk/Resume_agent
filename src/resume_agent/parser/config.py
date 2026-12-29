"""Settings and vocabulary: everything that tunes the parser without changing its logic."""
import re
from typing import Dict, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict

from resume_agent.parser import vocabulary
from resume_agent.parser.text import compact


class ParserSettings(BaseModel):
    """Numeric knobs. Pass your own instance to change them."""

    model_config = ConfigDict(frozen=True)

    min_gutter: float = 6  # pt of clear space needed between two columns
    ocr_dpi: int = 400
    ocr_language: str = "eng"  # e.g. "eng+deu"
    seg_gap: float = 0.9  # split a row into segments when gap > seg_gap * font size


# every dash a PDF may use between two dates, including the soft and the Unicode hyphen
DASH = "[-–—\u00ad\u2010\u2011\u2012\u2212]"


class Vocabulary:
    """Compiles the word lists of ``vocabulary.py`` into the patterns the parser uses."""

    NEW_BLOCK = "\f"  # marks a second work heading inside one section
    NO_DATES_EXPECTED = ("profile", "summary", "skills", "languages", "contact", "links")

    def __init__(self,
                 sections: Optional[Dict[str, Sequence[str]]] = None,
                 title_groups: Optional[Dict[str, str]] = None,
                 skill_groups: Optional[Dict[str, str]] = None,
                 keyword_patterns: Optional[Sequence[Tuple[str, str]]] = None):
        self.sections = dict(sections or vocabulary.SECTIONS)
        self.aliases = {compact(a): k for k, names in self.sections.items() for a in names}

        # dates
        self.month = r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
        self.date = (rf"(?:(?:\d{{1,2}}[\s-])?{self.month}[\s,.'’/-]*\d{{2,4}}"
                     rf"|\d{{1,2}}[/.-](?:19|20)\d{{2}}"
                     rf"|(?:19|20)\d{{2}}\s*[/.]\s*(?:1[0-2]|0?[1-9])(?!\d)|(?:19|20)\d{{2}})")
        self.date_range = re.compile(
            rf"(?P<start>{self.date})\s*(?:{DASH}|to|till|until)\s*"
            rf"(?P<end>{self.date}|present|current|now|till date|date)", re.I)
        # layout detection keeps to the plain dashes: widening it too changes the reading order
        self.layout_date_range = re.compile(self.date_range.pattern.replace(DASH, "(?:-|–|—)"), re.I)
        self.meta = re.compile(
            rf"^(?:{self.layout_date_range.pattern}|{self.date}|\d+(?:\.\d+)?\s*(?:%|cgpa|gpa|/\s*\d+)|remote)$", re.I)
        # a line that starts with its date: "2014 - 2016 | Title | Company"
        self.leading_date = re.compile(
            rf"^(?:(?:grad(?:uated|uation)?|expected|class of)\.?:?\s*)?"
            rf"(?P<only>{self.date}(?:\s*(?:{DASH}|to)\s*(?:{self.date}|present|current|now))?)"
            rf"\s*(?:\||[-–—](?=\s+[A-Za-z])(?!\s*(?:{self.date}|present|current|now|till)))", re.I)

        # contact details
        self.email = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
        self.phone = re.compile(r"(?<![\w/])\(?\+?\d[\d .()-]{8,16}\d(?![\w/])")
        self.url = re.compile(
            r"(?:https?://|www\.)[^\s|,•·●▪]+|(?:linkedin\.com|github\.com|gitlab\.com|twitter\.com|angel\.co|"
            r"behance\.net|stackoverflow\.com|medium\.com)/[^\s|,•·●▪]+|\b[\w-]+\.github\.io\b", re.I)

        # characters
        self.separator = re.compile(r"\s*[|•●▪■◦‣⋄◆♦∙⋅∣│｜\uf0b7\uf0a7]\s*|\s+·\s+")
        self.icon_font = re.compile(r"awesome|marvosym|academicons|wasy|icon|dingbat", re.I)
        self.bullet = re.compile(r"^[•●▪■◦‣·\-–*\uf0b7\uf0a7]+$")
        self.degree = re.compile(r"\b(bachelor|master|b\.?tech|m\.?tech|b\.?sc|m\.?sc|mba|ph\.?d|diploma|"
                                 r"university|college|school)\b", re.I)

        # word lists
        self.title_words = self.word_pattern(title_groups or vocabulary.TITLE_GROUPS)
        self.skill_hints = self.word_pattern(skill_groups or vocabulary.SKILL_GROUPS)
        self.keyword_rules = [(re.compile(rf"\b(?:{pattern})", re.I), section)
                              for pattern, section in (keyword_patterns or vocabulary.KEYWORD_PATTERNS)]

    @staticmethod
    def word_pattern(groups: Dict[str, str]):
        words = sorted({w.strip() for g in groups.values() for w in g.split(",")}, key=len, reverse=True)
        return re.compile(r"(?<![\w+])(?:" + "|".join(map(re.escape, words)) + r")(?![\w+])", re.I)
