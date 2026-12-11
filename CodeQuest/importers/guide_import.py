"""Import every guide into draft topic files of the editor-guides pack."""
import shutil
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

from core.pack_markdown import PackError, load_topic
from core.packs import GUIDE_PACK_ID
from importers.drafts import render_topic
from importers.extract import extract_topic
from importers.guide_formats import GuideTopic, split_topics

GUIDE_TRACK = "guides"
QUESTION_KINDS = {"typed", "recall", "blank", "diff"}     # a lesson without one is only reading
PACK_TOML = f'''id = "{GUIDE_PACK_ID}"
title = "My implementation guides"
version = "0.1.0"
format = 1

[[tracks]]
id = "{GUIDE_TRACK}"
title = "My guides"
order = 10
'''


@dataclass
class Config:
    sources: list[Path]
    priority: list[str] = field(default_factory=list)
    skip: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> "Config":
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        return cls([Path(s) for s in data.get("sources", [])], list(data.get("priority", [])),
                   list(data.get("skip", [])))

    def rank(self, name: str) -> int:
        """0 for the best pattern; files that match no pattern rank last."""
        return next((i for i, pattern in enumerate(self.priority) if fnmatch(name, pattern)),
                    len(self.priority))

    def guides(self) -> list[Path]:
        return [path for folder in self.sources for path in sorted(folder.glob("*.md"))
                if not any(fnmatch(path.name, pattern) for pattern in self.skip)]


@dataclass
class ImportReport:
    guides: int = 0
    topics: int = 0
    drafts: int = 0
    duplicates: list[str] = field(default_factory=list)   # "<key>: <loser> (kept <winner>)"
    errors: list[str] = field(default_factory=list)
    cards: dict[str, int] = field(default_factory=dict)
    snippets: int = 0


def choose_topics(config: Config, report: ImportReport) -> list[GuideTopic]:
    """One topic per key: the best-ranked guide wins, then the first one found."""
    best: dict[str, tuple[int, GuideTopic]] = {}
    for path in config.guides():
        report.guides += 1
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            report.errors.append(f"{path.name}: {exc}")
            continue
        for topic in split_topics(text, path.name):
            report.topics += 1
            rank = config.rank(path.name)
            if topic.key not in best:
                best[topic.key] = (rank, topic)
                continue
            kept = best[topic.key][1]
            if rank < best[topic.key][0]:
                best[topic.key] = (rank, topic)
                report.duplicates.append(f"{topic.key}: {kept.source} (kept {topic.source})")
            else:
                report.duplicates.append(f"{topic.key}: {topic.source} (kept {kept.source})")
    return [topic for _rank, topic in best.values()]


def import_guides(config: Config, pack_dir: Path) -> ImportReport:
    report = ImportReport()
    pack_dir = Path(pack_dir)
    drafts = pack_dir / "drafts"
    shutil.rmtree(drafts, ignore_errors=True)        # decisions live in review.json, not here
    (drafts / "topics").mkdir(parents=True)
    (drafts / "typing").mkdir(parents=True)
    if not (pack_dir / "pack.toml").exists():
        (pack_dir / "pack.toml").write_text(PACK_TOML, encoding="utf-8")
    for topic in choose_topics(config, report):
        draft = extract_topic(topic)
        name = draft.id.removeprefix("guides.")
        if any(card.kind in QUESTION_KINDS for card in draft.cards):
            path = drafts / "topics" / f"{name}.md"
            path.write_text(render_topic(draft, GUIDE_TRACK), encoding="utf-8")
            report.drafts += 1
            for card in draft.cards:
                report.cards[card.kind] = report.cards.get(card.kind, 0) + 1
            try:
                load_topic(path)
            except PackError as exc:
                report.errors.append(str(exc))
        if draft.snippets:
            text = "\n\n\n".join(draft.snippets) + "\n"
            (drafts / "typing" / f"{name}.py").write_text(text, encoding="utf-8")
            report.snippets += len(draft.snippets)
    return report