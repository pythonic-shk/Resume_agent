"""Layout-aware resume parser built only on PyMuPDF.

    from resume_agent.parser import build_parser
    raw = build_parser().parse("resume.pdf")     # RawResume
    raw.data            # the parsed JSON
    raw.evaluation      # schema evaluation (valid, issues)
    raw.resume()        # typed Resume model
"""
from .clock import Clock, FixedClock, SystemClock
from .config import ParserSettings, Vocabulary
from .factory import build_parser
from .resume_parser import ResumeParser


def parse(path, debug=None, heading_log=None):
    """One-call convenience: parse with the default wiring and return the ``RawResume``."""
    return build_parser().parse(path, debug=debug, heading_log=heading_log)


__all__ = ["build_parser", "parse", "ResumeParser", "ParserSettings", "Vocabulary",
           "Clock", "SystemClock", "FixedClock"]
