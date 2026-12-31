"""ResumeParser: coordinates the steps. It holds no parsing rules itself."""
import re

from typing import Dict, List, Optional, Sequence

import pymupdf

from resume_agent.model.layout import Line
from resume_agent.model.resume import RawResume, Resume
from resume_agent.model.sections import Contact, ListSection, OtherSection
from resume_agent.parser.contact import ContactDetails, ContactExtractor, ContactLeftovers
from resume_agent.parser.contact_extras import HeaderAddressFinder
from resume_agent.parser.link_targets import LinkTextResolver, bare
from resume_agent.places import PlaceMatcher
from resume_agent.parser.header_text import LetterSpacingJoiner, LinkFragmentFilter
from resume_agent.parser.dates import ExperienceCalculator
from resume_agent.parser.document_reader import DocumentLines, DocumentReader
from resume_agent.parser.post_processing import HeadingLog, SectionStep, UnknownHeadingResolver
from resume_agent.parser.profile import ProfileBuilder
from resume_agent.parser.references import ReferenceBook, ReferenceFactory
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.section_builders import ItemSplitter, SectionBuilderRegistry
from resume_agent.parser.section_content import SectionContent
from resume_agent.parser.sectionizer import Sectionizer

ENTRY_SECTIONS = ("work_experience", "education", "research")
SPLIT_INTO_ITEMS = ("profile", "contact", "links", "interests", "learning")


class DebugOverlay:
    """Draws each line's box, numbered in reading order."""

    @staticmethod
    def draw(doc, lines: Sequence[Line], out: str) -> None:
        for n, l in enumerate(lines):
            page = doc[l.page]
            page.draw_rect(l.bbox, color=(1, 0, 0), width=0.4)
            page.insert_text((l.bbox[0] - 2, l.bbox[1] + 4), str(n), fontsize=5, color=(0, 0, 1))
        doc.save(out)


class ResumeParser:
    def __init__(self, vocab: Vocabulary, reader: DocumentReader, sectionizer: Sectionizer,
                 resolver: UnknownHeadingResolver, steps: Sequence[SectionStep], splitter: ItemSplitter,
                 contacts: ContactExtractor, leftovers: ContactLeftovers, builders: SectionBuilderRegistry,
                 experience: ExperienceCalculator, profiles: ProfileBuilder):
        self._vocab, self._reader, self._sectionizer = vocab, reader, sectionizer
        self._resolver, self._steps, self._splitter = resolver, list(steps), splitter
        self._addresses = HeaderAddressFinder()
        self._spacing, self._fragments = LetterSpacingJoiner(), LinkFragmentFilter()
        self._contacts, self._leftovers = contacts, leftovers
        self._builders, self._experience, self._profiles = builders, experience, profiles

    def parse(self, path, debug: Optional[str] = None, heading_log: Optional[str] = None) -> RawResume:
        """Read a PDF. Returns the parsed JSON in a ``RawResume`` (already evaluated against the schema)."""
        doc = pymupdf.open(str(path))
        read = self._reader.read(doc)
        content = self._sort_into_sections(read)
        unknown = self._resolver.resolve(content)
        for step in self._steps:
            step.apply(content)
        if heading_log:
            HeadingLog(heading_log).write(str(path), unknown)

        book = ReferenceBook.from_content(content)  # positions, before lines are split into items
        for name in SPLIT_INTO_ITEMS:
            if content.has(name):
                content.lines[name] = self._splitter.split(content.lines[name])
        header = content.lines.pop("profile", [])

        body_refs = book.body_refs()
        body = [l for l in read.lines if any(r in body_refs for r in ReferenceFactory.of_line(l))]
        details = self._contacts.extract(doc, read.lines, read.margins, {id(l) for l in body})
        sections = self._build_sections(content, details)
        self._note_contact_positions(book, read, body, details)
        self._move_header_address(header, sections["contact"], book, read, content)
        header = self._spacing.apply(header)

        jobs = sections.get("work_experience", [])
        profile = self._profiles.build(details.name, header, jobs, self._experience.total(jobs))
        profile.details = self._fragments.apply(profile.details, sections["contact"].links)
        warnings = list(read.warnings)
        if "work_experience" not in sections:
            warnings.append("no work experience heading found")
        warnings += [f"unrecognised heading: {u['heading']} (filed under {u['filed_under']})" for u in unknown]

        resume = self._assemble(profile, sections, book, warnings)
        resume.profile.last_updated = read.last_updated
        self._file_web_links(resume, details)
        if debug:
            DebugOverlay.draw(doc, read.lines, debug)
        raw = RawResume(source_file=str(path), data=resume.model_dump())
        raw.evaluate()
        return raw

    # ------------------------------------------------------------------ steps
    def _sort_into_sections(self, read: DocumentLines) -> SectionContent:
        return self._sectionizer.split(read.lines)

    def _build_sections(self, content: SectionContent, details: ContactDetails) -> Dict[str, object]:
        """Every section's model; the contact block is merged into ``contact`` details."""
        referees = " ".join(content.get("reference")).lower()
        contact = Contact(emails=[e for e in details.emails if e.lower() not in referees],
                          phones=[p for p in details.phones if p.lower() not in referees],
                          links=details.links)
        sections: Dict[str, object] = {"contact": contact}
        for name in content.names():
            if name == "contact":
                contact.address, contact.other = self._leftovers.parse(content.lines["contact"])
            else:
                sections[name] = self._builders.builder_for(name).build(content.lines[name])
        return sections

    @staticmethod
    def _file_web_links(resume: Resume, details: ContactDetails) -> None:
        """A resume with its own "Links" section keeps web addresses there, not in ``contact``."""
        section = getattr(resume, "links", None)
        if not (section and section.items):
            return
        inside = [url for (page, box), url in zip(details.link_boxes, details.link_targets)
                  if any(ref.page_id == page and pymupdf.Rect(ref.bbox).intersects(pymupdf.Rect(box))
                         for ref in section.source_reference)]
        section.items = LinkTextResolver().section_items(section.items, list(dict.fromkeys(inside)))
        listed = {bare(item) for item in section.items}
        resume.contact.links = [u for u in resume.contact.links if bare(u) not in listed]

    def _move_header_address(self, header: List[str], contact: Contact, book: ReferenceBook,
                             read: DocumentLines, content: SectionContent) -> None:
        """An address under the name belongs to ``contact``, not to the profile details."""
        address = None if contact.address else self._addresses.find(header)
        if not address:
            return
        headings = {r for refs in content.headings.values() for r in refs}
        top = min((l.bbox[1] for l in read.lines
                   if l.page == 0 and headings & set(ReferenceFactory.of_line(l))), default=float("inf"))
        found = [l for l in read.lines if l.page == 0 and address in l.text and l.bbox[1] < top]
        if not found:  # further down the page it is a job's or a school's city
            return
        contact.address = PlaceMatcher().clean(address)
        header.remove(address)
        for ln in found:
            book.add("contact", ReferenceFactory.of_line(ln))

    def _note_contact_positions(self, book: ReferenceBook, read: DocumentLines, body: List[Line],
                                details: ContactDetails) -> None:
        """Name and contact details can sit anywhere, so find their lines."""
        name, v, body_ids = details.name, self._vocab, {id(l) for l in body}
        referees = set(book.of("reference"))
        for ln in read.lines:
            if id(ln) in body_ids:
                continue
            refs = [r for r in ReferenceFactory.of_line(ln) if r not in referees]
            if name and ln.page == 0 and name in ln.text:
                book.add("profile", refs)
            plain = v.date_range.sub(" ", ln.text)
            if v.email.search(plain) or v.url.search(plain) or v.phone.search(plain):
                book.add("contact", refs)
        for page_no, box in details.link_boxes:  # a link is cited where its hyperlink sits on the page
            rect = pymupdf.Rect(box)
            for ln in read.lines:
                if ln.page == page_no and id(ln) not in body_ids and rect.intersects(pymupdf.Rect(ln.bbox)):
                    book.add("contact", [r for r in ReferenceFactory.of_line(ln) if r not in referees])
        for page_no, reading in read.margins.items():  # the zoomed reading of the margins
            for w in reading.words:
                if v.email.search(w.text) or v.url.search(w.text) or v.phone.search(w.text):
                    book.add("contact", [(page_no, *x) for x in w.src])

    def _assemble(self, profile, sections: Dict[str, object], book: ReferenceBook,
                  warnings: List[str]) -> Resume:
        fields, others = Resume.model_fields, {}
        kwargs: Dict[str, object] = {"warnings": warnings}
        profile.source_reference = book.for_section("profile")
        kwargs["profile"] = profile
        for name, section in sections.items():
            if name in ENTRY_SECTIONS:
                kwargs[name] = section  # each entry carries its own references
                continue
            section.source_reference = book.for_section(name)
            if name == "contact":
                kwargs[name] = section
            elif name in fields and name not in ("others", "warnings", "profile"):
                kwargs[name] = section
            else:  # a heading the parser does not know ("other: Volunteering")
                heading = name[len("other: "):] if name.startswith("other: ") else name
                others[heading] = section
        kwargs["others"] = others
        return Resume(**kwargs)
