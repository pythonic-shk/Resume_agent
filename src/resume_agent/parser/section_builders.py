"""Turning the lines of each section into its model. One builder per kind of section.

To support a new section: add a model, add a builder (or reuse one) and register it
in ``SectionBuilderRegistry``. Nothing else changes.
"""
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Type

from ..model.sections import (AchievementsSection, CertificationSection, CourseworkSection, EducationEntry,
                              InterestsSection, LanguagesSection, LearningSection, LinksSection, ListSection,
                              OtherSection, ProjectsSection, ReferenceSection, ResearchEntry,
                              ResponsibilitiesSection, SkillsSection, SummarySection, WorkExperienceEntry)
from .config import Vocabulary
from .entries import EntryBuilder
from .references import ReferenceFactory


class SectionBuilder(ABC):
    @abstractmethod
    def build(self, lines: list):
        """The section's model, from its lines (``Text`` objects)."""


class ItemSplitter:
    """"a | • b" -> ["a", "b"]."""

    def __init__(self, vocab: Vocabulary):
        self._vocab = vocab

    def split(self, lines) -> List[str]:
        return [part for t in lines for part in self._vocab.separator.split(t) if part.strip(" -·")]


class ListSectionBuilder(SectionBuilder):
    """The lines as they are."""

    def __init__(self, model: Type[ListSection]):
        self._model = model

    def build(self, lines):
        return self._model(items=[str(t) for t in lines])


class SkillsSectionBuilder(ListSectionBuilder):
    """Skills and languages: re-join wrapped "Label: a, b," values, then one item per skill."""

    def __init__(self, model: Type[ListSection], vocab: Vocabulary, splitter: ItemSplitter):
        super().__init__(model)
        self._vocab, self._splitter = vocab, splitter

    def build(self, lines):
        if any(":" in t for t in lines):  # re-join wrapped values
            joined: list = []
            for t in lines:
                if joined and ":" not in t and not self._vocab.separator.search(joined[-1]):
                    joined[-1] += " " + t
                else:
                    joined.append(t)
            lines = joined
        items = [s.strip(" •-") for t in self._splitter.split(lines)
                 for s in re.split(r"[,|;•](?![^()]*\))", t.split(":", 1)[-1]) if s.strip(" •-")]
        return self._model(items=items)


class EntrySectionBuilder(SectionBuilder):
    """Education and research: one record per date range."""

    def __init__(self, model, entries: EntryBuilder):
        self._model, self._entries = model, entries

    def build(self, lines):
        return self._entries.build(lines, self._model)


class WorkExperienceBuilder(EntrySectionBuilder):
    """Jobs, possibly under several headings, with an overview kept apart."""

    def build(self, lines):
        return self._entries.build_work(lines, self._model)


class SectionBuilderRegistry:
    """Section name -> builder. Unknown names get a plain list of lines."""

    def __init__(self, vocab: Vocabulary, entries: EntryBuilder, splitter: ItemSplitter):
        lists = {"summary": SummarySection, "links": LinksSection, "interests": InterestsSection,
                 "learning": LearningSection, "certification": CertificationSection,
                 "projects": ProjectsSection, "achievements": AchievementsSection,
                 "responsibilities": ResponsibilitiesSection, "reference": ReferenceSection,
                 "coursework": CourseworkSection}
        self._builders: Dict[str, SectionBuilder] = {n: ListSectionBuilder(m) for n, m in lists.items()}
        self._builders["skills"] = SkillsSectionBuilder(SkillsSection, vocab, splitter)
        self._builders["languages"] = SkillsSectionBuilder(LanguagesSection, vocab, splitter)
        self._builders["work_experience"] = WorkExperienceBuilder(WorkExperienceEntry, entries)
        self._builders["education"] = EntrySectionBuilder(EducationEntry, entries)
        self._builders["research"] = EntrySectionBuilder(ResearchEntry, entries)
        self._fallback = ListSectionBuilder(OtherSection)

    def register(self, name: str, builder: SectionBuilder) -> None:
        self._builders[name] = builder

    def builder_for(self, name: str) -> SectionBuilder:
        return self._builders.get(name, self._fallback)
