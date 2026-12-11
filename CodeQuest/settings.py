import os
from dataclasses import dataclass
from pathlib import Path


TITLE = "Code Quest"
BASE_DIR = Path(__file__).resolve().parent
PACK_DIRS = (BASE_DIR / "packs" / "core",)


USER_DIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "CodeQuest"
PROGRESS_FILE = (USER_DIR / "progress.json")
# The pack the guide importer writes, and which guides it reads
GUIDE_PACK = USER_DIR / "packs" / "editor-guides"
GUIDES_CONFIG = BASE_DIR / "importers" / "guides.toml"
GUIDE_TRACK = "guides"


def pack_dirs() -> tuple[Path, ...]:
    """The packs to load now: the guide pack only once the importer has created it."""
    return PACK_DIRS + ((GUIDE_PACK,) if (GUIDE_PACK / "pack.toml").exists() else ())



BG = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
DIM = "#8b949e"
GREEN = "#3fb950"
RED = "#f85149"
YELLOW = "#e3b341"
BLUE = "#58a6ff"


# Typing Mode: colour per category from core.highlight
SYNTAX = {
    "text": TEXT,
    "keyword": "#ff7b72",
    "builtin": "#79c0ff",
    "definition": "#d2a8ff",
    "decorator": "#d2a8ff",
    "string": "#a5d6ff",
    "number": "#79c0ff",
    "comment": DIM,
}


@dataclass(frozen=True)
class GameMode:
    key: str
    title: str
    blurb: str
    milestone: str = "" # empty: playable now; otherwise the milestone that adds it
    

MODES = (
    GameMode("learn", "Learning Mode", "lessons with explanations, examples and questions, Unlock topics."),
    GameMode("typing", "Typing", "Type real Python code. WPM, Accuracy, Weak Spots."),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
    GameMode("guides", "Guide Mode", "Your MyCodeEditor implementation guides as Courses.", "M6"),
    GameMode("topic", "Topic Mode", "One Topic. Missed questions return until you know them.", "M7"),
    GameMode("exam", "Exam", "20 questions, 10 minutes, one try each, grade at the end.", "M7"),
)


@dataclass(frozen=True)
class TypingMode:
    key: str
    title: str
    blurb: str
    time_limit: int | None = None # seconds; None = until the text ends


TYPING_MODES = (
    TypingMode("time120", "Time 15 s", "Code against the clock: 15 seconds.", 15),
    TypingMode("time120", "Time 30 s", "Code against the clock: 30 seconds.", 30),
    TypingMode("time120", "Time 60 s", "Code against the clock: one minutes.", 60),
    TypingMode("time120", "Time 120 s", "Code against the clock: two minutes.", 120),
    TypingMode("snippet", "Snippet", "One complete function or class, start to end."),
)
