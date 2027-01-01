"""Name, email, phone, links and address."""
import difflib
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import unquote

import pymupdf
from pydantic import BaseModel, Field

from resume_agent.model.layout import Line
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.link_targets import LinkTextResolver
from resume_agent.parser.contact_extras import ShortPhoneFinder, SplitAddressRepairer
from resume_agent.parser.headings import HeadingMatcher
from resume_agent.parser.ocr import MarginReading
from resume_agent.parser.text import compact


class ContactDetails(BaseModel):
    name: Optional[str] = None
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    links: List[str] = Field(default_factory=list)
    # (page, rect) of every hyperlink the links above were read from: where to point source_reference
    link_boxes: List[Tuple[int, Tuple[float, float, float, float]]] = Field(default_factory=list)
    link_targets: List[str] = Field(default_factory=list)  # the address of each of those, in order


class NameFinder:
    """Score short, letters-only lines near the top of page 1. Matching the email address or
    profile URLs counts for more than font size."""

    def __init__(self, headings: HeadingMatcher):
        self._headings = headings

    def pick(self, lines: Sequence[Line], handles: str) -> Optional[str]:
        top = [l for l in lines if l.page == 0][:15]
        biggest = max((l.size for l in top), default=1)
        best, best_score = None, 0
        for line in top:
            for part in line.text.split(" | "):
                part = re.sub(r"\b(resume|curriculum vitae|cv)\b", "", part, flags=re.I).strip(" -–")
                words = part.split()
                if (not 1 <= len(words) <= 5 or self._headings.heading_of(part)
                        or not all(re.fullmatch(r"[^\W\d_]+(?:[.'’-][^\W\d_]*)*,?", w) for w in words)
                        or compact(part) in ("resume", "curriculumvitae", "cv")):
                    continue
                score = (2 * line.size / biggest + (0.5 if 2 <= len(words) <= 4 else 0)
                         + 2 * (line.size >= 0.6 * biggest  # a handle printed beside an icon is not the name
                                and any(len(w) > 2 and w.lower().strip(".,") in handles for w in words)))
                if score > best_score:
                    best, best_score = part, score
        return best


class HandleRepairer:
    """OCR drops letters. If a profile handle is almost the candidate's own name
    ("kama-radharamanan" for Kamal Radharamanan), use the name's spelling."""

    def repair(self, link: str, name: Optional[str]) -> str:
        parts = [w.lower() for w in re.findall(r"[^\W\d_]+", name or "")]
        if len(parts) < 2 or link.startswith(("mailto:", "tel:")):
            return link
        head, _, handle = link.rstrip("/").rpartition("/")
        key = handle.lower()
        if len(key) < 8:
            return link
        candidates = [parts[0] + sep + parts[-1] for sep in ("-", "", ".", "_")]
        if key in candidates:  # already the name, in one of its usual forms
            return link
        best = max(candidates, key=lambda c: difflib.SequenceMatcher(None, key, c).ratio())
        if difflib.SequenceMatcher(None, key, best).ratio() >= 0.9:
            return f"{head}/{best}"
        return link


class ContactExtractor:
    def __init__(self, vocab: Vocabulary, names: NameFinder, repairer: HandleRepairer):
        self._vocab, self._names, self._repairer = vocab, names, repairer
        self._short_phones, self._split_urls = ShortPhoneFinder(vocab.email), SplitAddressRepairer()

    def extract(self, doc, lines: Sequence[Line], margins: Dict[int, MarginReading],
                body_ids: set) -> ContactDetails:
        """Contact details come from the header; body lines (``body_ids``) are left out."""
        v = self._vocab
        body_boxes = [(l.page, pymupdf.Rect(l.bbox)) for l in lines if id(l) in body_ids]
        lines = [l for l in lines if id(l) not in body_ids]

        def covered(line):
            reading = margins.get(line.page)
            x0, y0, x1, y1 = line.bbox
            return bool(reading) and any(r.contains(pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2))
                                         for r in reading.areas)

        text = "\n".join([l.text for l in lines if not covered(l)] + [m.text for m in margins.values()])
        annotations = [(p.number, l["from"], l["uri"]) for p in doc for l in p.get_links() if l.get("uri")
                       and not any(pg == p.number and box.contains(pymupdf.Point(
                           (l["from"].x0 + l["from"].x1) / 2, (l["from"].y0 + l["from"].y1) / 2))
                           for pg, box in body_boxes)]  # hidden links
        links = [part for _, _, u in annotations for part in re.split(r"[\s|•·●▪;,]+", unquote(u))
                 if re.match(r"mailto:|tel:", part) or re.search(r"\w\.\w{2,}", part)]
        opened = [unquote(u) for _, _, u in annotations]
        links += [u for u in (u.rstrip(".)") for u in v.url.findall(text))
                  if not LinkTextResolver().shown_text_only(u, opened)]
        links += self._split_urls.find(doc[0])
        emails = v.email.findall(text)
        for u in links:
            if u.startswith("mailto:"):  # may be obfuscated: name.at.site.dot.com
                address = u[7:].split("?")[0]
                if "@" not in address:
                    address = address.replace(".at.", "@").replace(".dot.", ".")
                emails.append(address)
        phones = [self._balanced(p.strip()) for p in v.phone.findall(v.date_range.sub(" ", text))
                  if 10 <= len(re.sub(r"\D", "", p)) <= 13]
        phones += self._short_phones.find(text.split("\n"))
        unique = self._unique(links)  # one entry per address, ignoring scheme/www
        emails = list(dict.fromkeys(e.lower() for e in emails if "@" in e))
        if margins:  # OCR: fix near-miss handles, and an icon read as a letter glued to the address
            links = [self._repairer.repair(u, self._names.pick(lines, "")) for u in links]
            unique = self._unique(links)
            emails = [e for e in emails
                      if not any(0 < len(e) - len(o) <= 2 and e.endswith(o) for o in emails)]
        profiles = [k for k in unique if re.match(r"(linkedin|github)\.com/", k)]
        handles = " ".join([e.split("@")[0] for e in emails] + profiles).lower()
        return ContactDetails(name=self._names.pick(lines, handles), emails=emails,
                              phones=list(dict.fromkeys(phones)), links=list(unique.values()),
                              link_boxes=[(pg, (r.x0, r.y0, r.x1, r.y1)) for pg, r, _ in annotations],
                              link_targets=[unquote(u) for _, _, u in annotations])

    @staticmethod
    def _balanced(phone: str) -> str:
        """Drop an opening bracket that was never closed."""
        return phone[1:] if phone.startswith("(") and ")" not in phone else phone

    @staticmethod
    def _unique(links: Iterable[str]) -> Dict[str, str]:
        unique: Dict[str, str] = {}
        for u in links:
            if not u.startswith(("mailto:", "tel:")):
                unique.setdefault(re.sub(r"^(https?://)?(www\.)?|/$", "", u.lower()), u)
        return unique


_SITE = re.compile(r"\b(?:github|linked ?in|leet ?code|geeks ?for ?geeks|gfg|hacker ?rank|code ?chef|codeforces|"
                   r"stack ?overflow|behance|dribbble|kaggle|twitter|facebook|instagram|portfolio|blog)\b", re.I)


class ContactLeftovers:
    """What a contact block holds besides email, phone and links: the postal address, and personal
    details such as date of birth."""

    def __init__(self, vocab: Vocabulary):
        self._vocab = vocab

    def parse(self, lines: Iterable[str], links: Sequence[str] = ()) -> Tuple[Optional[str], Optional[List[str]]]:
        v = self._vocab
        targets = " ".join(re.sub(r"^(https?://)?(www\.)?", "", u.casefold()) for u in links)
        lines = [t for t in lines if not self._is_link_label(t, targets)]
        address, other = [], []
        for line in lines:
            rest = v.phone.sub("", v.url.sub("", v.email.sub("", line)))
            rest = re.sub(r"\b(e-?mail|phone|mobile|tel|contact|website|personal site|linkedin|"
                          r"github|address)\b\s*(no\.?)?\s*:?", "", rest, flags=re.I).strip(" ,;:|-·")
            if not rest:
                continue
            personal = re.match(r"(date of birth|dob|born|nationality|gender|marital|visa|passport)\b",
                                rest, re.I)
            (other if personal else address).append(rest)
        return (", ".join(address) if address else None), (other or None)

    @staticmethod
    def _is_link_label(line: str, targets: str) -> bool:
        """"GitHub /sohan" over a hyperlink that is already among the links."""
        if _SITE.search(line):
            return True
        words = re.findall(r"\w{4,}", line.casefold())
        return bool(targets and words and "," not in line and all(w in targets for w in words))
