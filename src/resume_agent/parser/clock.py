""""Today" as a dependency, so a result never depends on the day it was parsed."""
from abc import ABC, abstractmethod
from datetime import date


class Clock(ABC):
    @abstractmethod
    def today(self) -> date: ...


class SystemClock(Clock):
    def today(self) -> date:
        return date.today()


class FixedClock(Clock):
    """Always the same day: use it in tests, or to parse a resume as of the day it was written."""

    def __init__(self, day: date):
        self._day = day

    def today(self) -> date:
        return self._day
