# What the player has done, saved as a JSON in the user folder.
import json
import os
import shutil
from pathlib import Path


class Progress:
    def __init__(self, path: Path, data: dict | None = None):
        self.path = path
        data = data or {}
        self.xp: int = int(data.get("xp", 0))
        self.lessons: set[str] = set(data.get("lessons", []))
        self.questions: dict[str, dict[str, int]] = dict(data.get("questions", {}))
        self.typing: dict[str, dict] = dict(data.get("typing", {})) # typing mode -> best and runs
        self.highscores: list[dict] = list(data.get("highscores", [])) # Arcade, best first
        
    @classmethod
    def load(cls, path: Path) -> "Progress":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError:  # missing (first start) or unreadable: start fresh
            return cls(path)
        except ValueError:
            # Not valid JSON. Keep a copy for inspection; the next save overwrites the original.
            try:
                shutil.copyfile(path, path.with_suffix(".broken.json"))
            except OSError:
                pass
            return cls(path)
        return cls(path, data if isinstance(data, dict) else None)

    def record(self, question_id: str, correct: bool) -> None:
        entry = self.questions.setdefault(question_id, {"seen": 0, "correct": 0})
        entry["seen"] += 1
        entry["correct"] += int(correct)

    def complete_lesson(self, topic_id: str, points: int) -> None:
        self.lessons.add(topic_id)
        self.xp += points

    def record_typing(self, mode_key: str, wpm: float, accuracy: float) -> tuple[int, bool]:
        """Book a typing run. Returns (XP earned, whether it is a new personal best)."""
        entry = self.typing.setdefault(mode_key, {"best_wpm": 0.0, "runs": 0})
        entry["runs"] += 1
        new_best = wpm > entry["best_wpm"]
        if new_best:
            entry["best_wpm"] = round(wpm, 1)
        earned = round(wpm * accuracy / 1000) + (10 if new_best else 0)
        self.xp += earned
        return earned, new_best

    def add_highscore(self, score: int, level: int, date: str) -> int | None:
        """Keep the 10 best Arcade runs. Returns the new run's rank (1 = best) or None."""
        entry = {"score": score, "level": level, "date": date}
        self.highscores.append(entry)
        # sort() is stable: an older run with the same score stays ahead of the new one
        self.highscores.sort(key=lambda run: run["score"], reverse=True)
        del self.highscores[10:]
        return next((rank for rank, run in enumerate(self.highscores, 1) if run is entry), None)

    def best_wpm(self, mode_key: str) -> float:
        return self.typing.get(mode_key, {}).get("best_wpm", 0.0)

    def is_complete(self, topic_id: str) -> bool:
        return topic_id in self.lessons

    def save(self) -> bool:
        """Write atomically: a crash while saving cannot destroy the old file. False on failure."""
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions,
                "typing": self.typing, "highscores": self.highscores}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError:
            return False
        return True
    