import os
from dataclasses import dataclass
from pathlib import Path


TITLE = "Code Quest"
BASE_DIR = Path(__file__).resolve().parent
PACK_DIRS = (BASE_DIR / "packs" / "core",)

USER_DIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "CodeQuest"
PROGRESS_FILE = (USER_DIR / "progress.json")

BG = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
DIM = "#8b949e"
GREEN = "#3fb950"
RED = "#f85149"
YELLOW = "#e3b341"
BLUE = "#58a6ff"

@dataclass(frozen=True)
class GameMode:
    key: str
    title: str
    blurb: str
    milestone: str = "" # empty: playable now; otherwise the milestone that adds it
    

MODES = (
    GameMode("learn", "Learning Mode", "lessons with explanations, examples and questions, Unlock topics."),
    GameMode("typing", "Typing", "Type real Python code. WPM, Accuracy, Weak Spots.", "M3"),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level.", "M4"),
    GameMode("guides", "Guide Mode", "Your MyCodeEditor implementation guides as Courses.", "M6"),
    GameMode("topic", "Topic Mode", "One Topic. Missed questions return until you know them.", "M7"),
    GameMode("exam", "Exam", "20 questions, 10 minutes, one try each, grade at the end.", "M7"),
)