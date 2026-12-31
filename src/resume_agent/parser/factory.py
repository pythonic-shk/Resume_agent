"""The composition root: the only place where concrete classes are chosen and wired together.

Everything else depends on small abstractions, so a part can be swapped by passing a different
object here (another OCR source, another clock, your own vocabulary) without touching the rest.
"""
from typing import Optional

from resume_agent.parser.clock import Clock, SystemClock
from resume_agent.parser.config import ParserSettings, Vocabulary
from resume_agent.parser.contact import ContactExtractor, ContactLeftovers, HandleRepairer, NameFinder
from resume_agent.parser.dates import DateParser, ExperienceCalculator
from resume_agent.parser.document_reader import DocumentReader, PageReader
from resume_agent.parser.entries import EntryBuilder
from resume_agent.parser.headings import HeadingMatcher
from resume_agent.parser.ocr import MarginReader, OcrTextSource
from resume_agent.parser.page_layout import HeadingRailDetector, PageLayout
from resume_agent.parser.post_processing import EntryNoiseFilter, HyphenatedTitleJoiner, SkillLabelCleaner, SummaryContactMover, UnknownHeadingResolver
from resume_agent.parser.profile import ProfileBuilder, TitleFinder
from resume_agent.parser.reading_order import ColumnCandidateFinder, ColumnClassifier, ReadingOrder
from resume_agent.parser.resume_parser import ResumeParser
from resume_agent.parser.section_builders import ItemSplitter, SectionBuilderRegistry
from resume_agent.parser.sectionizer import Sectionizer
from resume_agent.parser.segments import SegmentBuilder
from resume_agent.parser.tables import RuledTableDetector, TableExtractor
from resume_agent.parser.words import NativeTextSource, WordExtractor


def build_parser(settings: Optional[ParserSettings] = None, vocab: Optional[Vocabulary] = None,
                 clock: Optional[Clock] = None) -> ResumeParser:
    settings, vocab, clock = settings or ParserSettings(), vocab or Vocabulary(), clock or SystemClock()
    headings = HeadingMatcher(vocab)
    dates = DateParser(vocab, clock)
    experience = ExperienceCalculator(dates, vocab, clock)

    extractor = WordExtractor(vocab)
    builder = SegmentBuilder(settings, vocab, headings)
    reading_order = ReadingOrder(ColumnClassifier(vocab, headings), ColumnCandidateFinder(settings, headings))
    ocr = OcrTextSource(settings, extractor)
    pages = PageReader(NativeTextSource(extractor), ocr, builder,
                       TableExtractor(RuledTableDetector(), builder, reading_order, headings),
                       PageLayout(HeadingRailDetector(settings, headings), reading_order))
    reader = DocumentReader(pages, MarginReader(settings, ocr, extractor))

    splitter = ItemSplitter(vocab)
    entries = EntryBuilder(dates, vocab)
    return ResumeParser(
        vocab=vocab, reader=reader, sectionizer=Sectionizer(vocab, headings, dates),
        resolver=UnknownHeadingResolver(vocab, dates),
        steps=[SummaryContactMover(vocab), EntryNoiseFilter(vocab), SkillLabelCleaner(), HyphenatedTitleJoiner()],
        splitter=splitter,
        contacts=ContactExtractor(vocab, NameFinder(headings), HandleRepairer()),
        leftovers=ContactLeftovers(vocab),
        builders=SectionBuilderRegistry(vocab, entries, splitter),
        experience=experience, profiles=ProfileBuilder(vocab, TitleFinder(vocab, experience)))
