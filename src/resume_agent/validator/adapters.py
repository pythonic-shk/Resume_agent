"""How each kind of section is checked: which pieces of output to ground, and where its references are.

One small class per kind of section. A new kind of section means a new adapter registered in
``AdapterRegistry``; no existing class changes.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Tuple

from resume_agent.model.resume import Resume
from resume_agent.model.sections import Contact, Entry, ListSection, Profile
from resume_agent.model.source_reference import SourceReference
from resume_agent.validator.grounding import GroundingPool, GroundingUnit

Holder = Tuple[str, List[SourceReference]]  # (what the references belong to, the references)


class SectionAdapter(ABC):
    @abstractmethod
    def holders(self, value) -> List[Holder]:
        """Every place in the section that must carry a source_reference."""

    @abstractmethod
    def pools(self, value, resume: Resume) -> List[GroundingPool]:
        """What to ground, grouped by the text it is grounded against."""


class ListSectionAdapter(SectionAdapter):
    """Summary, skills, projects...: every item against the section's references."""

    def holders(self, value: ListSection):
        return [("section", value.source_reference)]

    def pools(self, value: ListSection, resume):
        return [GroundingPool(label="items", references=value.source_reference,
                              units=[GroundingUnit(label=f"item {i}", text=t) for i, t in enumerate(value.items)])]


class EntrySectionAdapter(SectionAdapter):
    """Jobs, degrees, research: each entry's lines against that entry's own references."""

    def holders(self, value: List[Entry]):
        return [(f"entry {i}", e.source_reference) for i, e in enumerate(value)]

    def pools(self, value: List[Entry], resume):
        return [GroundingPool(label=f"entry {i}" + (f" ({e.dates})" if e.dates else ""),
                              references=e.source_reference,
                              units=[GroundingUnit(label=f"line {n}", text=t) for n, t in enumerate(e.lines)])
                for i, e in enumerate(value)]


class ProfileAdapter(SectionAdapter):
    """Name and header lines against the profile's references.

    The title may come from the latest job, so it is grounded against the profile's references
    plus those of the work entries. ``total_experience`` is not text from the PDF: it is
    computed, so it is not grounded here (a later rule recomputes it from the dates).
    """

    def holders(self, value: Profile):
        return [("section", value.source_reference)]

    def pools(self, value: Profile, resume: Resume):
        units = ([GroundingUnit(label="name", text=value.name)] if value.name else [])
        units += [GroundingUnit(label=f"detail {i}", text=t) for i, t in enumerate(value.details)]
        pools = [GroundingPool(label="profile", references=value.source_reference, units=units)]
        if value.title:
            jobs = [r for e in (resume.work_experience or []) for r in e.source_reference]
            pools.append(GroundingPool(label="title", references=value.source_reference + jobs,
                                       units=[GroundingUnit(label="title", text=value.title)]))
        return pools


class ContactAdapter(SectionAdapter):
    """Emails, phones, links, address: against the contact references (and hidden links behind them)."""

    def holders(self, value: Contact):
        return [("section", value.source_reference)]

    def pools(self, value: Contact, resume):
        units = [GroundingUnit(label=f"email {i}", text=t) for i, t in enumerate(value.emails)]
        units += [GroundingUnit(label=f"phone {i}", text=t) for i, t in enumerate(value.phones)]
        units += [GroundingUnit(label=f"link {i}", text=t) for i, t in enumerate(value.links)]
        if value.address:
            units.append(GroundingUnit(label="address", text=value.address))
        units += [GroundingUnit(label=f"other {i}", text=t) for i, t in enumerate(value.other or [])]
        return [GroundingPool(label="contact", references=value.source_reference, units=units)]


class AdapterRegistry:
    """Section name -> adapter. Unknown names are treated as a list section."""

    def __init__(self):
        entries, lists = EntrySectionAdapter(), ListSectionAdapter()
        self._adapters: Dict[str, SectionAdapter] = {
            "profile": ProfileAdapter(), "contact": ContactAdapter(),
            "work_experience": entries, "education": entries, "research": entries}
        self._fallback = lists

    def register(self, name: str, adapter: SectionAdapter) -> None:
        self._adapters[name] = adapter

    def for_section(self, name: str) -> SectionAdapter:
        return self._adapters.get(name, self._fallback)
