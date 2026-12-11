"""Write draft topic files in the pack format, and remember the review decisions."""
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from importers.extract import DraftCard, DraftTopic


def toml_string(text: str) -> str:
    """A TOML basic string: JSON escapes the same characters the same way."""
    return json.dumps(text, ensure_ascii=False)


def fenced(code: str, lang: str = "python") -> list[str]:
    """A code fence longer than any backtick run inside the code."""
    longest = max((len(run) for run in re.findall(r"`+", code)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence + lang, *code.splitlines(), fence]


def clean(text: str) -> str:
    """One line of prompt text that the topic parser cannot mistake for a special line."""
    text = " ".join(text.split()).lstrip(">:- ")
    return text.removeprefix("docs:").removeprefix("answers:")


def render_card(card: DraftCard) -> list[str]:
    explanation = [f"> {line}" if line else ">" for line in card.explanation.splitlines()]
    match card.kind:
        case "explain":
            body = [line for line in card.text.splitlines() if line.strip() != ":::"]
            return ["::: explain", *body, ":::"]
        case "example":
            return ["::: example", *fenced(card.text), ":::"]
        case "typed":
            flags = " ignore_case" if card.ignore_case else ""
            return [f"::: typed id={card.local_id}{flags}", clean(card.text),
                    "answers: " + " | ".join(card.answers), *explanation, ":::"]
        case "recall":
            return [f"::: recall id={card.local_id}", clean(card.text), *explanation, ":::"]
        case "blank" | "diff":
            flags = " fragment" if card.fragment else ""
            head = [f"::: blank id={card.local_id} difficulty={card.difficulty}{flags}", clean(card.text),
                    *fenced(card.code), ":::"]
            return (["::: example", *fenced(card.old), ":::", ""] if card.kind == "diff" else []) + head
    raise ValueError(f"unknown card kind {card.kind!r}")


def render_topic(draft: DraftTopic, track: str) -> str:
    lines = ["+++", f"id = {toml_string(draft.id)}", f"title = {toml_string(draft.title)}",
             f"track = {toml_string(track)}", f"source = {toml_string(draft.source)}", "+++", ""]
    for card in draft.cards:
        lines += [*render_card(card), ""]
    return "\n".join(lines)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


class Review:
    """Accept or reject drafts. Decisions survive a new import unless the draft changed."""

    def __init__(self, pack_dir: Path):
        self.pack_dir = Path(pack_dir)
        self.path = self.pack_dir / "review.json"
        try:
            self.decisions: dict[str, dict] = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.decisions = {}

    def drafts(self) -> list[Path]:
        folder = self.pack_dir / "drafts"
        return sorted(folder.glob("topics/*.md")) + sorted(folder.glob("typing/*.py"))

    def target(self, draft: Path) -> Path:
        """Where an accepted draft lives: topics/ or typing/ of the pack itself."""
        return self.pack_dir / draft.parent.name / draft.name

    def key(self, draft: Path) -> str:
        return f"{draft.parent.name}/{draft.name}"

    def status(self, draft: Path) -> str:
        """new, changed, accepted or rejected."""
        entry = self.decisions.get(self.key(draft))
        if entry is None:
            return "new"
        if entry["hash"] != file_hash(draft):
            return "changed"
        return entry["decision"]

    def accept(self, draft: Path) -> None:
        target = self.target(draft)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(draft, target)
        self._decide(draft, "accepted")

    def reject(self, draft: Path) -> None:
        self.target(draft).unlink(missing_ok=True)
        self._decide(draft, "rejected")

    def _decide(self, draft: Path, decision: str) -> None:
        self.decisions[self.key(draft)] = {"hash": file_hash(draft), "decision": decision}
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.decisions, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(temporary, self.path)