"""The lines of every section, as found, before they are turned into models."""
from typing import Dict, List


class SectionContent:
    """Section name -> its lines, and section name -> the heading lines that opened it.

    Lines are ``Text`` objects, so each one still knows where it came from.
    """

    def __init__(self):
        self.lines: Dict[str, list] = {}
        self.headings: Dict[str, list] = {}

    def names(self) -> List[str]:
        return list(self.lines)

    def get(self, name: str) -> list:
        return self.lines.get(name, [])

    def has(self, name: str) -> bool:
        return name in self.lines

    def open(self, name: str) -> list:
        return self.lines.setdefault(name, [])

    def add_heading_refs(self, name: str, refs: list) -> None:
        self.headings.setdefault(name, []).extend(refs)

    def take(self, name: str) -> list:
        """Remove a section and return its lines."""
        return self.lines.pop(name)

    def rename(self, old: str, new: str) -> None:
        self.lines[new] = self.lines.pop(old)
        self.headings[new] = self.headings.pop(old, [])

    def merge_into(self, target: str, source: str) -> None:
        """Append one section to another, heading positions included."""
        self.lines.setdefault(target, []).extend(self.lines.pop(source))
        self.headings.setdefault(target, []).extend(self.headings.pop(source, []))
