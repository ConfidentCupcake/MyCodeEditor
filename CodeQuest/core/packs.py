# Load content packs into one Bank and check how the files fit together.
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from core.pack_markdown import PackError, load_topic
from core.question import Question, Topic, Track
from core.typing_texts import load_snippet_file

GUIDE_PACK_ID = 'editor-guides'

@dataclass
class Bank:
    tracks: dict[str, Track] = field(default_factory=dict)
    topics: dict[str, Topic] = field(default_factory=dict)
    questions: dict[str, Question] = field(default_factory=dict)
    snippets: list[str] = field(default_factory=list)
    guide_snippets: list[str] = field(default_factory=list)
    errors: list[PackError] = field(default_factory=list)
    
    def sorted_tracks(self) -> list[Track]:
        return sorted(self.tracks.values(), key=lambda track: track.order)
    
    def topics_of(self, track_id: str) -> list[Topic]:
        """Topics of one track in file-name order (01_ ..., 02_ ...)."""
        return sorted((t for t in self.topics.values() if t.track == track_id), key=lambda topic: topic.path.name)
    
def load_bank(pack_dirs: Iterable[Path]) -> Bank:
    """Load every pack. Broken files are collected in bank.errors; they never stop the game."""
    bank = Bank()
    for pack_dir in pack_dirs:
        _load_pack(bank, Path(pack_dir))
    _check_references(bank)
    return bank


def _load_pack(bank: Bank, pack_dir: Path) -> None:
    manifest = pack_dir / "pack.toml"
    try:
        meta = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        bank.errors.append(PackError(manifest, 1, str(exc)))
        return
    for order, entry in enumerate(meta.get("tracks", [])):
        try:
            bank.tracks[entry["id"]] = Track(entry["id"], entry["title"], entry.get("order", order))
        except (KeyError, TypeError):
            bank.errors.append(PackError(manifest, 1, "every [[tracks]] entry needs id and title"))
    for path in sorted((pack_dir / "topics").rglob("*.md")):
        try:
            topic = load_topic(path)
        except PackError as exc:
            bank.errors.append(exc)
            continue
        if topic.id in bank.topics:
            bank.errors.append(PackError(path, 1, f"topic id {topic.id!r} is used twice"))
            continue
        bank.topics[topic.id] = topic
        for question in topic.questions:
            if question.id in bank.questions:
                message = f"question id {question.id!r} is used twice"
                bank.errors.append(PackError(path, question.line, message))
            else:
                bank.questions[question.id] = question
    snippets = bank.guide_snippets if meta.get("id") == GUIDE_PACK_ID else bank.snippets
    for path in sorted((pack_dir / "typing").glob("*.py")):
        try:
            snippets += load_snippet_file(path)
        except SyntaxError as exc:
            bank.errors.append(PackError(path, exc.lineno or 1, f"not valid Python: {exc.msg}"))
        except OSError as exc:
            bank.errors.append(PackError(path, 1, str(exc)))


def _check_references(bank: Bank) -> None:
    for topic in bank.topics.values():
        if topic.track not in bank.tracks:
            bank.errors.append(PackError(topic.path, 1, f"unknown track {topic.track!r}"))
        for required in topic.requires:
            if required not in bank.topics:
                bank.errors.append(PackError(topic.path, 1, f"requires unknown topic {required!r}"))