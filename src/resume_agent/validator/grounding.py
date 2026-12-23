"""Grounding: how much of what the parser output is really in the PDF where it says it is."""
from collections import Counter
from typing import List, Optional

from pydantic import BaseModel, Field

from resume_agent.model.source_reference import SourceReference
from resume_agent.model.validation import GroundingLevel, GroundingResult, UnitGrounding
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.normalizer import TextNormalizer
from resume_agent.validator.source_text import SourceTextProvider


class GroundingUnit(BaseModel):
    """One piece of output to check: a skill, an entry line, a name."""

    label: str
    text: str


class GroundingPool(BaseModel):
    """Units that share the same cited text. A word in the PDF can ground only as many output
    words as it occurs in the PDF, so a word repeated in the output but printed once does not pass."""

    label: str
    references: List[SourceReference] = Field(default_factory=list)
    units: List[GroundingUnit] = Field(default_factory=list)


class GroundingChecker:
    """The rule, in full:

    1. Take the PDF words inside each cited box (and hidden link addresses behind them).
    2. Split every output unit into words with the same normaliser.
    3. Match as a multiset: each PDF word can be used once.
    4. unit ratio = matched / words;  section ratio = all matched / all words (so long text counts more).
    5. Level: ratio >= grounded_threshold grounded, >= minor_threshold minor, else ungrounded.

    No randomness, no model: the same parsed JSON and PDF always give the same percentage.
    """

    def __init__(self, settings: ValidatorSettings, normalizer: TextNormalizer, provider: SourceTextProvider):
        self._settings, self._normalizer, self._provider = settings, normalizer, provider

    def check(self, pools: List[GroundingPool]) -> GroundingResult:
        units: List[UnitGrounding] = []
        matched = total = 0
        source_total = source_used = 0
        for pool in pools:
            source = self._provider.read(pool.references)
            if not source.verifiable:
                units += [self._unverifiable(pool, u) for u in pool.units if self._normalizer.tokens(u.text)]
                continue
            available = Counter(source.tokens)
            for unit in pool.units:
                result = self._match(pool, unit, available)
                if result is None:
                    continue
                units.append(result)
                matched, total = matched + result.matched, total + result.total
            source_total += len(source.tokens)
            source_used += len(source.tokens) - sum(available.values())
        verifiable = any(u.level != GroundingLevel.NOT_VERIFIABLE for u in units)
        return GroundingResult(
            version=self._settings.grounding_version, verifiable=verifiable, matched=matched, total=total,
            ratio=(matched / total) if verifiable and total else (1.0 if verifiable else None),
            utilisation=(source_used / source_total) if source_total else None, units=units)

    # ------------------------------------------------------------------ one unit
    def _match(self, pool: GroundingPool, unit: GroundingUnit, available: Counter) -> Optional[UnitGrounding]:
        tokens = self._normalizer.tokens(unit.text)
        if not tokens:
            return None
        missing, matched = [], 0
        for t in tokens:
            if available[t] > 0:
                available[t] -= 1
                matched += 1
            else:
                missing.append(t)
        ratio = matched / len(tokens)
        return UnitGrounding(label=self._label(pool, unit), matched=matched, total=len(tokens), ratio=ratio,
                             level=self._level(ratio), missing=missing[:self._settings.max_missing_words])

    def _level(self, ratio: float) -> GroundingLevel:
        if ratio >= self._settings.grounded_threshold:
            return GroundingLevel.GROUNDED
        if ratio >= self._settings.minor_threshold:
            return GroundingLevel.MINOR
        return GroundingLevel.UNGROUNDED

    def _unverifiable(self, pool: GroundingPool, unit: GroundingUnit) -> UnitGrounding:
        n = len(self._normalizer.tokens(unit.text))
        return UnitGrounding(label=self._label(pool, unit), matched=0, total=n, ratio=None,
                             level=GroundingLevel.NOT_VERIFIABLE)

    @staticmethod
    def _label(pool: GroundingPool, unit: GroundingUnit) -> str:
        return unit.label if pool.label == unit.label else f"{pool.label}: {unit.label}"
