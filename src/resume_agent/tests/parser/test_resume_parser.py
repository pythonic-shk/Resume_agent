"""Tests for the resume parser: every section and its source_reference.

    pip install pytest pymupdf
    pytest -v                      # everything
    pytest -k resume_1             # one resume
    pytest -k source_reference     # one kind of check

Add a resume: put the PDF in resumes/ and a JSON file in expected/.
"""
import datetime
import difflib
import functools
import json
import re
import unicodedata
from pathlib import Path

import pymupdf
import pytest

from resume_agent.parser import FixedClock, build_parser

HERE = Path(__file__).parent
CASES = {p.stem: json.loads(p.read_text(encoding="utf-8"))
         for p in sorted((HERE / "expected").glob("*.json"))}
ENTRY_SECTIONS = ("work_experience", "education", "research")
OCR_MATCH = 0.85                # how closely OCR text must match the expected text


# ---------------------------------------------------------------- helpers
def norm(text):
    """Letters and digits only, so spacing, case, dashes and wrapping don't matter."""
    return "".join(c for c in unicodedata.normalize("NFKC", str(text)).lower() if c.isalnum())


def words(text):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", str(text)).lower()))


def found(needle, haystack, fuzzy=False, whole=False):
    """whole=True: match whole words only ("Sage" must not be found in "usage")."""
    if whole:
        return f" {words(needle)} " in f" {words(haystack)} "
    n, h = norm(needle), norm(haystack)
    if n in h:
        return True
    if not fuzzy or len(n) < 6 or not h:
        return False
    match = difflib.SequenceMatcher(None, h, n, autojunk=False).find_longest_match()
    start = max(0, match.a - match.b)
    return difflib.SequenceMatcher(None, h[start:start + len(n)], n, autojunk=False).ratio() >= OCR_MATCH


def url(link):
    return re.sub(r"^(https?://)?(www\.)?|/+$", "", link.strip().lower())


@functools.lru_cache(maxsize=None)
def parse(case):
    """The parser's JSON for one resume, parsed as of the date in its expected file
    (so "Present" does not move every month)."""
    spec = CASES[case]
    path = HERE / "resumes" / spec["resume"]
    assert path.exists(), f"{case}: missing PDF {path}"
    clock = FixedClock(datetime.date.fromisoformat(spec["as_of"]))
    return build_parser(clock=clock).parse(path).data


def section(case, name):
    result = parse(case)
    assert name in result, f"{case}: section '{name}' is missing"
    return result[name]


def items_of(value):
    return value["items"] if isinstance(value, dict) else value


def references(case, name):
    value = section(case, name)
    if name in ENTRY_SECTIONS:
        return [r for entry in value for r in entry.get("source_reference", [])]
    return value.get("source_reference", [])


@functools.lru_cache(maxsize=None)
def document(case):
    return pymupdf.open(HERE / "resumes" / CASES[case]["resume"])


@functools.lru_cache(maxsize=None)
def text_at(case, page_no, bbox):
    """Words of the PDF inside a reference box, read independently of the parser."""
    rect = pymupdf.Rect(bbox)
    return " ".join(w[4] for w in document(case)[page_no].get_text("words")
                    if rect.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)))


def locator(case, refs, whole=False):
    """Returns is_referenced(text). Text PDFs: read the words inside the boxes.
    Scans: there is no text layer and OCR of small crops is not repeatable, so the
    expected file gives a point on page 1 for each string ("anchors")."""
    pages = len(document(case))
    refs = [r for r in refs if 0 <= r["page_id"] < pages]
    if not CASES[case].get("ocr"):
        here = " ".join(text_at(case, r["page_id"], tuple(r["bbox"])) for r in refs)
        return lambda text: found(text, here, whole=whole)

    anchors = CASES[case]["anchors"]

    def is_referenced(text):
        if text not in anchors:
            return None             # not checkable
        point = pymupdf.Point(*anchors[text])
        return any(r["page_id"] == 0 and (pymupdf.Rect(r["bbox"]) + (-2, -2, 2, 2)).contains(point)
                   for r in refs)

    return is_referenced


def same_entry(expected, entry):
    """Entries are matched by type, else by "match" text (table rows), else by dates."""
    if expected.get("type") or entry.get("type"):
        return expected.get("type") == entry.get("type")
    if "match" in expected:             # the name/title is in the first lines of the entry
        return found(expected["match"], " ".join(entry["lines"][:2]))
    return norm(expected["dates"]) == norm(entry.get("dates"))


def report(case, name, problems):
    assert not problems, f"\n{case} / {name}:\n  - " + "\n  - ".join(problems)


def params(select):
    return [pytest.param(case, name, id=f"{case}-{name}")
            for case, spec in CASES.items() for name in select(spec)]


# ---------------------------------------------------------------- content
@pytest.mark.parametrize("case", CASES)
def test_sections_present(case):
    actual = set(parse(case)) - {"warnings"}
    expected = set(CASES[case]["sections"])
    report(case, "sections", [f"missing section: {s}" for s in sorted(expected - actual)]
           + [f"unexpected section: {s}" for s in sorted(actual - expected)])


@pytest.mark.parametrize("case", CASES)
def test_profile(case):
    profile, want = section(case, "profile"), CASES[case]["profile"]
    problems = []
    for key in ("name", "title"):
        accepted = want[key] if isinstance(want[key], list) else [want[key]]
        if norm(profile.get(key)) not in {norm(a) for a in accepted}:
            problems.append(f"{key}: expected {want[key]!r}, got {profile.get(key)!r}")
    total = profile.get("total_experience") or {}
    accepted = want["total_experience_months"]
    accepted = accepted if isinstance(accepted, list) else [accepted]    # an ambiguous date allows two
    if total.get("months") not in accepted:
        problems.append(f"total_experience: expected {' or '.join(map(str, accepted))} months, "
                        f"got {total.get('months')}")
    if "months_if_latest_ongoing" in want and total.get("months_if_latest_ongoing") != want["months_if_latest_ongoing"]:
        problems.append(f"months_if_latest_ongoing: expected {want['months_if_latest_ongoing']}, "
                        f"got {total.get('months_if_latest_ongoing')}")
    report(case, "profile", problems)


@pytest.mark.parametrize("case", CASES)
def test_contact(case):
    contact, want = section(case, "contact"), CASES[case]["contact"]
    problems = []
    for key, clean in (("emails", str.lower), ("phones", lambda p: re.sub(r"\D", "", p)),
                       ("links", url)):
        got = {clean(v) for v in contact.get(key, [])}
        need = {clean(v) for v in want[key]}
        extra = got - need - {clean(v) for v in want.get(f"{key}_optional", [])}
        problems += [f"{key}: missing {v}" for v in sorted(need - got)]
        problems += [f"{key}: should not be here: {v}" for v in sorted(extra)]
    address = contact.get("address", "")
    problems += [f"address: missing {t!r}" for t in want.get("address_contains", []) if not found(t, address)]
    report(case, "contact", problems)


@pytest.mark.parametrize("case,name", params(lambda s: s.get("lists", {})))
def test_list_section(case, name):
    want, fuzzy = CASES[case]["lists"][name], CASES[case].get("ocr", False)
    items = items_of(section(case, name))
    joined = " ".join(items)
    problems = []
    if "items" in want:
        got = {norm(i): i for i in items}
        need = {norm(i): i for i in want["items"]}
        problems += [f"missing item: {need[k]!r}" for k in need if k not in got]
        problems += [f"unexpected item: {got[k]!r}" for k in got if k not in need]
    got = {norm(i) for i in items}
    problems += [f"missing item: {i!r}" for i in want.get("includes", []) if norm(i) not in got]
    problems += [f"missing text: {t!r}" for t in want.get("contains", []) if not found(t, joined, fuzzy)]
    problems += [f"text from another section: {t!r}" for t in want.get("excludes", []) if found(t, joined, whole=True)]
    report(case, name, problems)


@pytest.mark.parametrize("case,name", params(lambda s: s.get("entries", {})))
def test_entry_section(case, name):
    want, fuzzy = CASES[case]["entries"][name], CASES[case].get("ocr", False)
    entries = section(case, name)
    problems = []
    if len(entries) != len(want):
        problems.append(f"expected {len(want)} entries, got {len(entries)}: "
                        f"{[e.get('dates') for e in entries]}")
    for expected in want:
        label = expected.get("type") or expected.get("match") or expected["dates"]
        matches = [e for e in entries if same_entry(expected, e)]
        if not matches:
            problems.append(f"no entry for {label}")
            continue
        text = " ".join(matches[0]["lines"])
        problems += [f"[{label}] missing text: {t!r}" for t in expected.get("contains", [])
                     if not found(t, text, fuzzy)]
        problems += [f"[{label}] has text from elsewhere: {t!r}" for t in expected.get("excludes", [])
                     if found(t, text, whole=True)]
    report(case, name, problems)


# ---------------------------------------------------------------- source_reference
@pytest.mark.parametrize("case,name", params(lambda s: s["sections"]))
def test_source_reference_shape(case, name):
    value, doc = section(case, name), document(case)
    problems = []
    if name in ENTRY_SECTIONS:
        problems += [f"entry {e.get('dates')} has no source_reference"
                     for e in value if not e.get("source_reference")]
    refs = references(case, name)
    if not refs:
        problems.append("no source_reference")
    for n, ref in enumerate(refs):
        missing = {"page_id", "block_id", "line_ids", "bbox"} - set(ref)
        if missing:
            problems.append(f"ref {n}: missing keys {sorted(missing)}")
            continue
        if not 0 <= ref["page_id"] < len(doc):
            problems.append(f"ref {n}: page_id {ref['page_id']} does not exist")
            continue
        page = doc[ref["page_id"]]
        x0, y0, x1, y1 = ref["bbox"]
        if not (x0 < x1 and y0 < y1 and (page.rect + (-1, -1, 1, 1)).contains(pymupdf.Rect(ref["bbox"]))):
            problems.append(f"ref {n}: bbox {ref['bbox']} is empty or outside the page")
        if not ref["line_ids"]:
            problems.append(f"ref {n}: empty line_ids")
        if not CASES[case].get("ocr"):          # OCR block ids cannot be re-derived
            lines = {w[6] for w in page.get_text("words") if w[5] == ref["block_id"]}
            if not set(ref["line_ids"]) <= lines:
                problems.append(f"ref {n}: block {ref['block_id']} / lines {ref['line_ids']} "
                                "not found by page.get_text('words')")
    report(case, f"{name} source_reference", problems)


def link_targets(case) -> set:
    with pymupdf.open(HERE / "resumes" / CASES[case]["resume"]) as doc:
        return {link["uri"] for page in doc for link in page.get_links() if link.get("uri")}


@pytest.mark.parametrize("case,name", params(lambda s: s["sections"]))
def test_source_reference_text(case, name):
    """The referenced positions must hold the section's own content, and no other."""
    spec = CASES[case]
    value = section(case, name)
    problems, checked = [], []

    def check(refs, needed, forbidden, label=""):
        is_referenced, is_whole = locator(case, refs), locator(case, refs, whole=True)
        for text in needed:
            result = is_referenced(text)
            checked.append(result is not None)
            if result is False and text not in link_targets(case):  # a link's address is not printed
                problems.append(f"{label}not at referenced position: {text!r}")
        problems.extend(f"{label}reference also covers: {t!r}" for t in forbidden if is_whole(t))

    if name in ENTRY_SECTIONS:
        for entry in value:
            want = next((w for w in spec["entries"].get(name, []) if same_entry(w, entry)), {})
            check(entry.get("source_reference", []), want.get("contains", []),
                  want.get("excludes", []), f"[{entry.get('dates')}] ")
    else:
        if name == "profile":
            needed, forbidden = [spec["profile"]["name"]], []
        elif name == "contact":
            needed, forbidden = spec["contact"]["emails"] + spec["contact"]["phones"], []
        else:
            want = spec["lists"].get(name, {})
            needed = want.get("items", []) + want.get("contains", []) + want.get("includes", [])
            forbidden = want.get("excludes", [])
        check(references(case, name), needed, forbidden)
    if not any(checked):
        problems.append("nothing could be checked: no entry or text matched the expected file")
    report(case, f"{name} source_reference", problems)
