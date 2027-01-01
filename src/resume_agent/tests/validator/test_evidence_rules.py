"""The evidence rules and the fixes that came with them, on small inputs."""
import re

import pytest

from resume_agent.model.layout import Line
from resume_agent.model.sections import Contact, SkillsSection
from resume_agent.parser.config import Vocabulary
from resume_agent.parser.page_furniture import PageFurnitureFilter
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.rules.evidence import MissedDatesRule, ValueShapeRule


@pytest.mark.parametrize("dash", ["-", "\u2013", "\u00ad", "\u2010"])
def test_every_dash_is_read_between_dates(dash):
    assert Vocabulary().date_range.search(f"Sept 2020 {dash} Aug 2021")


def _line(text, page, y):
    return Line(text=text, size=10, bold=False, bbox=(40, y, 200, y + 10), page=page)


def test_repeated_footer_is_removed_and_dated():
    lines = [_line("Body", 0, 300), _line("February 16, 2024 | 1", 0, 800),
             _line("More", 1, 300), _line("February 16, 2024", 1, 800), _line("2", 1, 800)]
    kept, updated = PageFurnitureFilter().split(lines, [842, 842])
    assert [l.text for l in kept] == ["Body", "More"] and updated == "February 16, 2024"


def test_a_single_page_keeps_its_bottom_line():
    lines = [_line("2019 - 2021", 0, 800)]
    assert PageFurnitureFilter().split(lines, [842])[0] == lines


class _Context:
    def __init__(self, name, value):
        self.name, self.value, self.settings = name, value, ValidatorSettings()


def _codes(rule, name, value):
    return [i.code for i in rule.check(_Context(name, value))]


def test_shape_rule_flags_placeholders_empties_and_duplicates():
    contact = Contact(emails=["x@x.com"], links=["http://www.a.io", "www.a.io"])
    assert _codes(ValueShapeRule(), "contact", contact) == ["PLACEHOLDER_VALUE", "DUPLICATE_LINK"]
    assert _codes(ValueShapeRule(), "skills", SkillsSection(items=[])) == ["SECTION_EMPTY"]
    assert _codes(ValueShapeRule(), "skills", SkillsSection(items=["Python"])) == []


def test_every_capped_code_belongs_to_a_rule():
    from pathlib import Path

    import resume_agent.validator.rules.evidence as evidence
    source = "".join(f.read_text(encoding="utf-8") for f in Path(evidence.__file__).parent.glob("*.py"))
    assert all(re.search(f'"{code}"', source) for code in ValidatorSettings().issue_caps)
