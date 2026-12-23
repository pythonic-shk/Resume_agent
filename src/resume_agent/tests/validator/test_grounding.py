"""The grounding rule, on a fake PDF: exact numbers for the cases in the design."""
import pytest

from resume_agent.model.validation import GroundingLevel
from resume_agent.validator.config import ValidatorSettings
from resume_agent.validator.grounding import GroundingChecker, GroundingPool, GroundingUnit
from resume_agent.validator.normalizer import TextNormalizer

from resume_agent.tests.validator.helpers import FakeSource, ref


def ground(source_text, items, scanned=False, settings=None):
    checker = GroundingChecker(settings or ValidatorSettings(), TextNormalizer(), FakeSource(source_text, scanned))
    pool = GroundingPool(label="skills", references=[ref()],
                         units=[GroundingUnit(label=f"item {i}", text=t) for i, t in enumerate(items)])
    return checker.check([pool])


def test_everything_in_the_pdf_is_100_percent_and_utilisation_shows_what_was_left_out():
    result = ground("Python Go TypeScript FastAPI", ["Python", "Go", "TypeScript"])
    assert result.percent == 100.0
    assert result.utilisation == 0.75  # FastAPI was in the cited text but not in the output


def test_an_invented_word_lowers_the_percentage_and_is_named():
    result = ground("Python Go TypeScript FastAPI", ["Python", "Go", "Rust"])
    assert result.percent == 66.7
    bad = [u for u in result.units if u.level == GroundingLevel.UNGROUNDED]
    assert [u.missing for u in bad] == [["rust"]]


def test_a_word_printed_once_cannot_ground_it_twice():
    result = ground("Python", ["Python", "Python"])
    assert result.percent == 50.0


@pytest.mark.parametrize("pdf_text,output", [
    ("cost-\nefficient way", "cost-efficient way"),      # line-wrap hyphenation
    ("Senior Engineer | Acme", "senior engineer, acme"),  # case and separators
    ("• Built APIs", "Built APIs"),                       # bullets
    ("C++, Go & Rust", "C++ Go Rust"),
    ("Küster", "KÜSTER"),                                 # accents survive, case does not matter
])
def test_formatting_differences_do_not_matter(pdf_text, output):
    assert ground(pdf_text, [output]).percent == 100.0


def test_numbers_must_match_exactly():
    result = ground("Engineer 2019 to 2021", ["Engineer 2018 to 2021"])
    assert result.units[0].missing == ["2018"]
    assert result.percent < 100


@pytest.mark.parametrize("pdf_text,ratio,level", [
    ("a b c d e f g h i j", 1.0, GroundingLevel.GROUNDED),
    ("a b c d e f g h i x", 0.9, GroundingLevel.MINOR),      # 9 of 10
    ("a b c d e x y z q w", 0.5, GroundingLevel.UNGROUNDED),  # 5 of 10
])
def test_levels_follow_the_thresholds(pdf_text, ratio, level):
    unit = ground(pdf_text, ["a b c d e f g h i j"]).units[0]
    assert unit.ratio == pytest.approx(ratio) and unit.level == level


def test_thresholds_are_settings_not_constants():
    strict = ValidatorSettings(grounded_threshold=1.0, minor_threshold=0.95)
    assert ground("a b c d e f g h i x", ["a b c d e f g h i j"], settings=strict).units[0].level \
        == GroundingLevel.UNGROUNDED


def test_a_scanned_page_is_not_verifiable_and_gives_no_percentage():
    result = ground("anything", ["x"], scanned=True)
    assert result.verifiable is False and result.ratio is None and result.percent is None
    assert result.units[0].level == GroundingLevel.NOT_VERIFIABLE


def test_pieces_with_no_words_are_skipped():
    result = ground("Python", ["Python", " | • "])
    assert len(result.units) == 1 and result.percent == 100.0


def test_the_section_percentage_counts_long_text_more_than_short_text():
    # 2 words fully found + 8 words, 4 of them found: 6 of 10 words overall
    result = ground("one two a b c d", ["one two", "a b c d w x y z"])
    assert result.percent == 60.0


def test_pools_do_not_share_words():
    checker = GroundingChecker(ValidatorSettings(), TextNormalizer(), FakeSource("Python"))
    pool = lambda label: GroundingPool(label=label, references=[ref()],
                                       units=[GroundingUnit(label="x", text="Python")])
    assert checker.check([pool("entry 0"), pool("entry 1")]).percent == 100.0
