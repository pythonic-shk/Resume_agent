"""Headings, header text and split dates from the second round of feedback."""
import pytest

from resume_agent.parser.link_targets import LinkTextResolver
from resume_agent.places import PlaceMatcher
from resume_agent.parser.header_text import LetterSpacingJoiner, LinkFragmentFilter
from resume_agent.parser.vocabulary import SECTIONS
from resume_agent.validator.rules.evidence import SplitDateRule, ValueShapeRule


@pytest.mark.parametrize("heading", ["research", "research experience"])
def test_research_headings_open_the_research_section_only(heading):
    assert [name for name, aliases in SECTIONS.items() if heading in aliases] == ["research"]


@pytest.mark.parametrize("heading", ["extra curricular", "extra curriculars", "extracurricular activities"])
def test_extracurricular_headings_are_interests_only(heading):
    assert [name for name, aliases in SECTIONS.items() if heading in aliases] == ["interests"]


def test_letter_spaced_words_are_joined():
    assert LetterSpacingJoiner().apply(["W E B", "D E V E L O P E R", "Pune"]) == ["WEB DEVELOPER", "Pune"]


def test_pieces_of_a_link_leave_the_details():
    assert LinkFragmentFilter().apply([".site.com", "Pune"], ["www.site.com"]) == ["Pune"]


def test_only_an_unjoined_month_range_counts_as_split():
    assert SplitDateRule._OPEN.match("May 2019 - | Software Intern")
    assert not SplitDateRule._OPEN.match("May 2019 - July 2019")
    assert not SplitDateRule._OPEN.match("2022 - | Community Builder")  # open-ended, written like that


@pytest.mark.parametrize("value", ["a@example.com", "youremail@site.in", "name@gmail.com", "name.surname@corp.com",
                                   "me@name.com"])
def test_template_addresses_are_placeholders(value):
    assert ValueShapeRule._FAKE.search(value)


def test_a_real_looking_address_is_not_a_placeholder():
    assert not ValueShapeRule._FAKE.search("surname.k@gmail.com")


@pytest.mark.parametrize("heading", ["research interest", "research interests", "research and interests"])
def test_research_interests_are_interests(heading):
    assert [name for name, aliases in SECTIONS.items() if heading in aliases] == ["interests"]


@pytest.mark.parametrize("text", ["Bengaluru, Karnataka", "San Francisco, CA ,", "Greater Seattle Area",
                                  "Mapo-gu, Seoul, Republic of Korea", "Pune, Maharashtra, India - 411001",
                                  "Salem, Tamil Nadu", "Address: London, UK"])
def test_locations_are_recognised(text):
    assert PlaceMatcher().is_place(text)


@pytest.mark.parametrize("text", ["GENERATIVE AI", "Bootstrap, Tailwind, SCSS", "react, js",
                                  "Indian Institute of Technology, Roorkee", "Founder, CTO", "Python, Java"])
def test_other_text_is_not_a_location(text):
    assert not PlaceMatcher().is_place(text)


def test_labels_are_replaced_by_the_addresses_behind_them():
    items = LinkTextResolver().section_items(["Github:// someone", "site.io/x"],
                                             ["https://github.com/someone", "https://site.io/x", "mailto:a@b.co"])
    assert items == ["https://github.com/someone", "https://site.io/x"]


def test_a_printed_label_over_a_longer_address_is_dropped():
    assert LinkTextResolver().shown_text_only("https://site.com", ["https://site.com/engineer"])
    assert not LinkTextResolver().shown_text_only("https://site.com", ["https://site.com", "https://site.com/a"])
