"""Keeping the resumes the user says were handled wrongly: the future calibration set."""
import datetime
import hashlib
import json
from abc import ABC, abstractmethod
from pathlib import Path

from resume_agent.ui.service import Analysis


class FeedbackStore(ABC):
    @abstractmethod
    def save(self, analysis: Analysis, section: str, note: str) -> Path:
        """Records one complaint and returns where it was saved."""


class FolderFeedbackStore(FeedbackStore):
    """One folder per resume: the PDF, its output and every note about it."""

    def __init__(self, root: Path):
        self._root = Path(root)

    def save(self, analysis: Analysis, section: str, note: str) -> Path:
        folder = self._root / hashlib.sha256(analysis.pdf).hexdigest()[:12]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "resume.pdf").write_bytes(analysis.pdf)
        self._write(folder / "parsed.json", analysis.data)
        self._write(folder / "report.json", analysis.report.model_dump(mode="json"))
        notes_file = folder / "notes.json"
        notes = json.loads(notes_file.read_text(encoding="utf-8")) if notes_file.exists() else []
        notes.append({"at": datetime.datetime.now().isoformat(timespec="seconds"), "file": analysis.filename,
                      "model": analysis.model, "section": section, "note": note.strip()})
        self._write(notes_file, notes)
        return folder

    @staticmethod
    def _write(path: Path, value) -> None:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
