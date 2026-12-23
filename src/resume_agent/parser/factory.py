"""The composition root: the only place where concrete classes are chosen and wired together.

Everything else depends on small abstractions, so a part can be swapped by passing a different
object here (another OCR source, another clock, your own vocabulary) without touching the rest.
"""
from typing import Optional

from .clock import Clock, SystemClock
from .config import ParserSettings, Vocabulary
from .contact import ContactExtractor, ContactLeftovers, HandleRepairer, NameFinder
from .dates import DateParser, ExperienceCalculator
from .document_reader import DocumentReader, PageReader
from .entries import EntryBuilder
from .headings import HeadingMatcher
from .ocr import MarginReader, OcrTextSource
from .page_layout import HeadingRailDetector, PageLayout
from .post_processing import EntryNoiseFilter, ResearchRelabeler, SummaryContactMover, UnknownHeadingResolver
from .profile import ProfileBuilder, TitleFinder
from .reading_order import ColumnCandidateFinder, ColumnClassifier, ReadingOrder
from .resume_parser import ResumeParser
from .section_builders import ItemSplitter, SectionBuilderRegistry
from .sectionizer import Sectionizer
from .segments import SegmentBuilder
from .tables import RuledTableDetector, TableExtractor
from .words import NativeTextSource, WordExtractor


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
        steps=[ResearchRelabeler(dates), SummaryContactMover(vocab), EntryNoiseFilter(vocab)],
        splitter=splitter,
        contacts=ContactExtractor(vocab, NameFinder(headings), HandleRepairer()),
        leftovers=ContactLeftovers(vocab),
        builders=SectionBuilderRegistry(vocab, entries, splitter),
        experience=experience, profiles=ProfileBuilder(vocab, TitleFinder(vocab, experience)))
