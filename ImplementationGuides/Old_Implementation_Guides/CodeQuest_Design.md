# Code Quest — design and structure

A game that teaches Python, lexers, parsers, syntax highlighting, PyQt/Qt, Cython and
looking up documentation. It plays like **Linux-Quiz** (`Pygame_Linux_Test`): questions
fall from the sky and you shoot them by typing the answer. Unlike Linux-Quiz, the
questions are **code**: fill in the blanks, type the missing line, predict the output,
put shuffled lines in order, find the bug, or write a function that passes tests.

It runs standalone, and later also as a tab inside MyCodeEditor.

Three more pillars:
- A **Typing mode** in the style of minimalist typing-test sites: you type real Python code against the clock (section 11).
- **Your own implementation guides** become lessons and questions through an importer. That covers `Implementation_Topics/`, `ImplementationGuides/` and `NewTopics/` (section 12).
- **Content packs**: new lessons and topics are plain Markdown files that are hot-reloaded and validated, so the game keeps growing (section 13).

---

## 1. Key decisions

| Decision | Choice | Why |
|---|---|---|
| Framework | **PyQt5**, not pygame | You want to learn Qt, and building the game *is* the Qt course. Qt also gives you highlighted code (QScintilla, your own `NeutronLexer`), real text input, Markdown (`QTextDocument.setMarkdown`) and a doc viewer for free. Pygame would need all of that hand-made. |
| Architecture | Same as Linux-Quiz | State stack, `GameMode` dataclass, JSON question bank, checker, score, progress. Section 8 maps each Linux-Quiz class to its Qt version. |
| Core vs. UI | `core/` has **no Qt imports** | Questions, checker, score, progress and lessons can be tested with plain pytest. |
| Repository | A separate repo, `CodeQuest`, next to `Pygame_Linux_Test` | Runs on its own. MyCodeEditor embeds it through one small function (section 14). |
| Checking code | Compare **ASTs**, not strings | `json.dumps(x)` and `json.dumps( x )`, or `'a'` and `"a"`, count as the same answer. Being graded this way also teaches you the `ast` module. |
| Questions | Hand-written Markdown, **guide imports** and **generators** | You write topics in Markdown (section 13). The importer turns your 34 implementation guides into drafts. Generators mine the MyCodeEditor source and the stdlib for endless Arcade questions. You review every draft before it is used. |
| Content | **Packs** (`packs/<id>/`) | The game ships with a `core` pack; your guide imports and later additions are separate packs. Adding content never needs a code change. |
| Typing mode | Its own screen; the logic is Qt-free | `core/typing_session.py` can be tested without a window. It only borrows the *genre* of minimalist typing tests, not MonkeyType's look or code (section 11). |

---

## 2. Game modes

Defined exactly like Linux-Quiz's `settings.MODES`. One `GameMode` dataclass decides how a run behaves.

| Mode | What it is | Rules |
|---|---|---|
| **Arcade** | **Complete the code and answer questions.** Endless, mixed topics, highscore | Falling code panels. About 60 % are completion (blanks, a missing line, a small OLD→NEW change) and 40 % are questions (typed, multiple choice, predict the output). A panel with several blanks takes one hit per blank. It gets faster each level; 3 lives, combo multiplier. Uses only topics you have unlocked, including imported guide topics. |
| **Typing** | Type real Python code; WPM and accuracy | Sub-modes Time / Snippet / Tokens / Memory / Weak spots / My guides / Zen (section 11). Your personal bests count toward XP. |
| **Guide mode** | Your implementation guides as lessons | Pick a chapter (e.g. *Topic 37: Incremental syntax highlighting*). Its lessons, quizzes, exercises and code become a Learning-mode course (section 12). |
| **Topic mode** (Themen) | Pick a track, then a topic (e.g. *Lexer → regex tokenizers*) | Medium speed. Missed questions come back until you know them. |
| **Learning mode** (Lernmodus) | Lessons: explanation → example → guided questions | Nothing falls. Hints, an explanation after every answer, doc links. A finished lesson unlocks its topic for Arcade and Topic mode. |
| **Build-Along** (part of Learning) | Build a real project step by step | Each step fills blanks in a growing project file. At the end the project runs (a calculator, a highlighter, an AST viewer…). |
| **Workshop** (Werkstatt) | Write real functions | `code` questions: you get a starter file and hidden tests run in a subprocess. In MyCodeEditor this opens in the real editor. |
| **Boss fight** | The end of each topic | One big snippet with 4–8 blanks. Each correct blank is one hit on the boss. Wrong answers make it advance. |
| **Exam** (Prüfung) | 20 questions, 10 minutes, one try each | No feedback until the end. Grade on the IHK scale, reused from Linux-Quiz. |
| **Review** (Wiederholen) | Spaced repetition | Asks the questions that are *due* (Leitner boxes, section 7). The best mode for remembering. |
| **Daily quest** | 10 questions, the same for everyone that day | Seeded random. Optional online board, reusing Linux-Quiz's Firebase code. |

```python
# settings.py
from dataclasses import dataclass, field

from core.question import Kind

# Arcade = completing code + answering questions
ARCADE = frozenset({Kind.BLANK, Kind.LINE, Kind.DIFF, Kind.TYPED, Kind.CHOICE, Kind.OUTPUT})


@dataclass(frozen=True)
class GameMode:
    key: str
    title: str
    blurb: str
    screen: str                      # "arena" | "lesson" | "workshop" | "exam" | "typing" | "guides"
    kinds: frozenset = ARCADE        # question kinds this mode may ask
    speed: float = 0                 # px/s at level 1; 0 = enemies hover
    max_enemies: int = 1
    spawn_interval: float = 0.6
    lives: int | None = None
    endless: bool = False
    levels: bool = False
    question_limit: int | None = None
    time_limit: float | None = None
    one_try: bool = False
    explain: bool = False
    requeue: bool = False
    feedback: bool = True
    hints: bool = False
    needs_track: bool = False
    needs_topic: bool = False
    due_only: bool = False           # Review: only Leitner-due questions
    boss: bool = False


ALL = frozenset(Kind)

MODES = (
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level.",
             "arena", speed=22, max_enemies=2, spawn_interval=7, lives=3, endless=True, levels=True),
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots.", "typing"),
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses.",
             "guides", kinds=ALL, explain=True, hints=True),
    GameMode("topic", "Topic mode", "One topic. Missed questions return until you know them.",
             "arena", speed=16, max_enemies=2, spawn_interval=9, requeue=True,
             needs_track=True, needs_topic=True),
    GameMode("learn", "Learning mode", "Lessons, examples, hints and explanations. Unlocks topics.",
             "lesson", kinds=ALL, explain=True, hints=True, needs_track=True),
    GameMode("workshop", "Workshop", "Write real code. Hidden tests decide.",
             "workshop", kinds=frozenset({Kind.CODE}), hints=True, needs_track=True),
    GameMode("boss", "Boss fights", "One big snippet, many blanks. Every blank is a hit.",
             "arena", kinds=frozenset({Kind.BLANK, Kind.LINE}), speed=8, lives=3, boss=True,
             needs_track=True),
    GameMode("exam", "Exam", "20 questions, 10 minutes, one try each, grade at the end.",
             "exam", kinds=ALL - {Kind.CODE}, question_limit=20, time_limit=600,
             one_try=True, feedback=False),
    GameMode("review", "Review", "Spaced repetition: what is due today.",
             "arena", speed=0, one_try=True, explain=True, due_only=True),
)
```

---

## 3. Question kinds

Each kind has its own input widget and checker. The kinds marked as Arcade kinds work as falling enemies.

| Kind | Example | Input | Check | Arcade kind |
|---|---|---|---|---|
| `typed` | “Which stdlib module splits Python source into tokens?” → `tokenize` | line edit | normalized text + aliases | ✔ |
| `choice` | “Which parser handles precedence with binding powers?” A) LL(1) B) **Pratt** C) LR | keys 1–4 | index | ✔ |
| `blank` | `payload = ____.dumps(self.renderer(self.editor.____()))` | one blank at a time | aliases **or** AST compare of the filled code | ✔ |
| `line` | A function with one line missing | full-width line edit | AST compare of the whole snippet | ✔ |
| `diff` | Shows a guide's OLD block; what changed in NEW is blanked | like `blank` | like `blank` | ✔ (short ones) |
| `output` | `print("".join(reversed("lexer")))` → `rexel` | line edit | text, or `repr(literal_eval(...))` | ✔ |
| `order` | Shuffled lines of a recursive-descent `parse_term()` | drag & drop list (Parsons problem) | the order, or AST compare | – |
| `bug` | 8 lines of a tokenizer; which line has the off-by-one? | click a line / type its number | line number | – |
| `docs` | “Run `help(str.partition)`. What does it return if `sep` is missing?” | line edit + embedded doc viewer | text | – |
| `code` | “Write `tokenize(src) -> list[tuple[str, str]]`” | the editor | hidden tests in a subprocess | – |
| `recall` | A guide's knowledge check: “Why is `_prev_state` insufficient to resume the scanner?” | think or type, then reveal the lesson passage | **self-graded** (Again / Hard / Good), feeds Leitner | – |

### Blank syntax: `{? answer | alias ?}`

Blanks are written inline in the code, so a question reads like real code:

```
payload = {?json?}.dumps(self.renderer(self.editor.{?text|toPlainText?}()))
```

- `{?` … `?}` never occurs in valid Python, so blanks cannot clash with `[[0]]`, f-string `{{`, or dunders like `__init__`. Using `__` as the marker would clash with dunders.
- The first alias is the solution. Aliases are split on `|`.
- A **missing line** is simply a blank that fills a whole line, so `line` questions use the same parser.

---

## 4. Sample questions (JSON form)

You normally **write** questions in Markdown (section 13), which is much easier to author. The loader turns them into the structure below. Generators and the guide importer can also write this JSON directly.

```json
{
  "track": "lexer",
  "title": "Lexers",
  "topics": [
    {"id": "tokens",   "title": "What is a token?",        "requires": ["python.strings"], "lesson": "lexer/01_tokens.md"},
    {"id": "regex",    "title": "Regex tokenizers",         "requires": ["lexer.tokens", "python.regex"]},
    {"id": "machine",  "title": "Hand-written state machine", "requires": ["lexer.regex"]},
    {"id": "tokenize", "title": "Python's tokenize module", "requires": ["lexer.tokens"]},
    {"id": "qsci",     "title": "QsciLexerCustom",          "requires": ["lexer.machine", "pyqt.signals"]}
  ],
  "questions": [
    {
      "id": "lexer.regex.finditer", "kind": "blank", "topic": "regex", "difficulty": 2,
      "prompt": "Loop over every token match and get the name of the group that matched.",
      "code": "TOKEN_RE = re.compile(r\"(?P<NUMBER>\\d+)|(?P<NAME>[A-Za-z_]\\w*)|(?P<OP>[-+*/()])|(?P<SKIP>\\s+)\")\nfor match in TOKEN_RE.{?finditer?}(source):\n    kind = match.{?lastgroup?}",
      "explanation": "finditer yields a Match for each token. lastgroup is the name of the named group that matched, so it becomes the token type.",
      "docs": ["https://docs.python.org/3/library/re.html#re.Match.lastgroup"]
    },
    {
      "id": "lexer.qsci.start_styling", "kind": "line", "topic": "qsci", "difficulty": 3,
      "prompt": "QScintilla must be told where styling starts.",
      "code": "def styleText(self, start, end):\n    {?self.startStyling(start)?}\n    text = self.editor().text()[start:end]\n    for kind, value in tokenize(text):\n        self.setStyling(len(value.encode(\"utf-8\")), STYLES[kind])",
      "explanation": "startStyling sets the position; each setStyling then styles the next N **bytes**. That is why the length is measured in UTF-8 bytes, not characters.",
      "docs": ["https://qscintilla.com/#lexer/custom"]
    },
    {
      "id": "lexer.tokenize.number", "kind": "typed", "topic": "tokenize", "difficulty": 1,
      "prompt": "tokenize: token type of 3.14?",
      "answers": ["NUMBER", "tokenize.NUMBER", "token.NUMBER"], "ignore_case": true,
      "explanation": "Python's tokenizer has no separate float type: ints, floats and complex numbers are all NUMBER."
    },
    {
      "id": "python.json.dumps", "kind": "blank", "topic": "json", "track": "python", "difficulty": 1,
      "prompt": "Serialize the rendered editor text to a JSON string.",
      "code": "payload = {?json?}.dumps(self.renderer(self.editor.{?text|toPlainText?}()))",
      "explanation": "json.dumps returns a str; json.dump writes to a file. QScintilla uses text(), QPlainTextEdit uses toPlainText().",
      "source": "MyCodeEditor"
    },
    {
      "id": "parser.pratt.choice", "kind": "choice", "topic": "pratt", "track": "parser", "difficulty": 2,
      "prompt": "Which parsing technique handles operator precedence with binding powers?",
      "choices": ["Pratt parsing", "LL(1) table parsing", "Regex matching", "Shunting yard without a stack"],
      "explanation": "A Pratt parser gives each operator a left and a right binding power and loops while the next operator binds tighter."
    },
    {
      "id": "python.strings.reversed", "kind": "output", "topic": "strings", "track": "python", "difficulty": 1,
      "code": "print(\"\".join(reversed(\"lexer\")))", "answers": ["rexel"],
      "explanation": "reversed() returns an iterator over the characters; join glues them into a str."
    },
    {
      "id": "pyqt.signals.timer", "kind": "blank", "topic": "signals", "track": "pyqt", "difficulty": 1,
      "prompt": "Call self._tick every 16 ms.",
      "code": "self.timer = QTimer(self)\nself.timer.{?timeout?}.{?connect?}(self._tick)\nself.timer.{?start?}(16)",
      "explanation": "A signal (timeout) is connected to a slot (any callable). start(ms) begins the repeating timer."
    }
  ]
}
```

The `"track"` field on a question is only needed when a file mixes tracks. Normally the file's track is used.

---

## 5. Curriculum (tracks → topics → boss)

Each topic has: a lesson (Learning mode) → 10–30 questions (Arcade, Topic and Review mode) → a boss. The bosses build toward the **Build-Along projects** in section 6.

| Track | Topics | Boss |
|---|---|---|
| **1 · Python basics** | values & types, strings, lists/tuples, dicts/sets, if/loops, functions, exceptions, comprehensions, modules/imports, files & `pathlib`, `json`, classes, dataclasses, typing | a to-do CLI with JSON storage |
| **2 · Python advanced** | iterators & generators, closures, decorators, context managers, dunder methods, `enum`, `re`, `functools`, `itertools`, `match` | a generator-based line reader with `@contextmanager` |
| **3 · Docs & tools** | `help()`, `dir()`, `inspect`, `pydoc`, reading signatures, docs.python.org, doc.qt.io (C++ → PyQt translation), PEP 8, venv/pip, ruff, pytest, git | “doc hunt”: answers only found in the docs |
| **4 · Lexers** | characters & positions, token types, regex lexer (`finditer`, `lastgroup`), state machine, strings/escapes/comments, INDENT/DEDENT, `tokenize`, incremental lexing with saved state (as in your `PythonCheckpointCache`), error tokens | a complete tokenizer for a mini language |
| **5 · Parsers** | grammars/BNF, precedence & associativity, recursive descent, Pratt parsing, AST dataclasses, evaluating/interpreting, errors & recovery, Python's `ast`, `NodeVisitor`/`NodeTransformer` | a calculator language with variables and functions |
| **6 · Syntax highlighting** | `QSyntaxHighlighter`, `QsciLexerCustom`, `startStyling`/`setStyling` in bytes, style IDs, themes from JSON, multi-line state, speed | your own lexer highlighting a live editor |
| **7 · PyQt / Qt** | `QApplication` & the event loop, widgets & layouts, signals/slots, `QMainWindow`/menus/actions/shortcuts, dialogs, `QDockWidget`, QSS styling, `QSettings`, Model/View, `QPainter`/`paintEvent`, `QGraphicsView`, `QTimer`, `QThread`/`QProcess` | a mini editor: open/save, menus, a dock, a status bar |
| **8 · Visualization** | drawing with `QPainter`, tree layout, an AST viewer, a token-stream view, a call graph, `QGraphicsScene` interaction | an AST viewer for any `.py` file |
| **9 · Cython** | why it is fast, `cdef` types, `.pyx`, building with `setup.py`, `cython -a` (annotate), profiling, benchmarks | speed race: your Python lexer vs. your Cython lexer (as `lexer_fast.pyx` does in MyCodeEditor) |
| **10 · MyCodeEditor internals** | imported from your guides (section 12): command palette, diagnostics & Problems, Ruff/LSP, folding, minimap, incremental highlighting, triple-quoted strings, spelling, service health, detachable tabs… | each chapter's IMPLEMENTATION STEPs as a diff boss |

The guide topics are also **tagged into tracks 4–9**, so they appear in those tracks too. For example, Topic 37 (incremental highlighting) and Topic 45 (triple-quoted strings) show up in *Lexers* and *Syntax highlighting*. Topics 47 and 52 (language-server transport) show up in *PyQt / Qt* (`QProcess`) and *Docs & tools*.

Topics have prerequisites (`requires`). The **skill map** screen draws them as a graph, coloured by mastery.

---

## 6. Learning mode and Build-Along

A **lesson** is a list of cards in one Markdown file with front matter:

```markdown
---
id: lexer.tokens
title: What is a token?
questions: [lexer.tokens.what, lexer.tokens.count, lexer.tokenize.number]
---
::: explain
A **lexer** turns text into tokens: `x = 3.14` → NAME `x`, OP `=`, NUMBER `3.14`.
:::

::: example run
import io, tokenize
for tok in tokenize.generate_tokens(io.StringIO("x = 3.14\n").readline):
    print(tokenize.tok_name[tok.type], repr(tok.string))
:::

::: docs https://docs.python.org/3/library/tokenize.html
Find out what `generate_tokens` expects as its argument.
:::

::: question lexer.tokens.count
:::
```

Card types:
- `explain`: rendered Markdown.
- `example run`: highlighted code with a **Run** button; the output appears below.
- `docs`: opens the page in the doc panel (a `QWebEngineView` or your browser) and/or shows `pydoc` text, plus a question about it. This is how “how to look things up” is taught: by doing it.
- `question <id>`: any question kind, with hints and an explanation.
- `build <project> <step>`: Build-Along.

**Build-Along projects** live in `~/CodeQuest/projects/<name>/`, so you can also open them in MyCodeEditor:

1. **calc**: lexer → parser → interpreter, in the console
2. **highlighter**: `QPlainTextEdit` + `QSyntaxHighlighter` using the calc lexer
3. **quest-renderer**: you rewrite the lexer that Code Quest itself uses to colour code (`core/highlight.py`). A setting, “Use my lexer”, switches the game to *your* lexer.
4. **ast-viewer**: `QTreeWidget` + `QGraphicsView` tree drawing
5. **fast-lexer**: the same lexer in Cython, with a benchmark screen
6. **mini-editor**: `QMainWindow`, menus, docks, open/save. This is the bridge to understanding MyCodeEditor.

Each step is a `blank`/`line` template of the *next version of a real file*. When you solve it, the filled file is written to disk and the project runs.

---

## 7. Scoring, levels, unlocks, Review

- **Points** work as in Linux-Quiz: `10 × difficulty × multiplier`; the combo multiplier goes up every 5 hits (max ×5).
- **XP** is the sum of all points ever earned. Your **player level** is XP-based, and in MyCodeEditor it also feeds the cat (`CatController.add_xp`).
- **Unlocks**: a topic enters Arcade only after its lesson is done. A *Free play* setting turns this off.
- **Mastery** of a topic is the share of its questions in Leitner box ≥ 3. It colours the skill map.
- **Leitner boxes** (spaced repetition) are stored per question id:

```python
INTERVAL_DAYS = (0, 1, 3, 7, 16, 35)   # box 0..5

def review(entry, correct, today):
    box = min(entry.box + 1, 5) if correct else 1
    return Entry(box=box, due=today + timedelta(days=INTERVAL_DAYS[box]))
```

- **Badges** (optional): “First lexer”, “No-hint boss”, “Combo 25”, “Read the docs ×10”.

Progress is stored by **question id**, so ids must never change. The validator (section 10) checks that every id is unique.

---

## 8. Porting the Linux-Quiz architecture to PyQt

This table is also your PyQt study guide: every row is one Qt concept.

| Linux-Quiz (pygame) | Code Quest (PyQt5) | Qt concept learned |
|---|---|---|
| `Game` + `while running` loop | `GameWindow(QMainWindow)` + `QTimer(16 ms)` calling `tick(dt)` | event loop, timers |
| `states` list, `push/pop/reset` | the same list + a `QStackedWidget` | stacked widgets, ownership, `deleteLater` |
| `BaseState.handle(event)` | `keyPressEvent`, signals of child widgets | event handling, signals/slots |
| `BaseState.update(dt)` | `Screen.tick(dt)` (**not** `update`: `QWidget.update()` already exists and schedules a repaint) | name clashes with Qt methods |
| `overlay = True` (pause) | a semi-transparent child widget over the arena | stacking, `paintEvent`, transparency |
| `button()` + `spots` | `QPushButton` styled with QSS | widgets, stylesheets |
| `ListMenu` | `QListWidget` with keyboard navigation | item views |
| `InputBox` (hand-made) | `QLineEdit` (cursor, selection, IME and undo for free) | input widgets, `returnPressed` |
| `Enemy` surfaces | `EnemyItem(QGraphicsObject)` in a `QGraphicsScene` | graphics view framework |
| `pygame.SCALED` | `view.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)` in `resizeEvent` | scaling, resize events |
| `particle.explosion` | small `QGraphicsItem`s, or a `ParticleOverlay` like `cozy/power_mode.py` | painting, animation |
| `play_sound` | `QSoundEffect` (QtMultimedia) | multimedia |
| `progress.py`, `score.py` | the same, in `core/` (Qt-free) | – |
| `online/firebase.py` | reuse it; network calls go to a `QThread` or `QNetworkAccessManager` | threads, async networking |

### The state stack in Qt

```python
# ui/window.py
from PyQt5.QtCore import QElapsedTimer, QTimer
from PyQt5.QtWidgets import QMainWindow, QStackedWidget


class GameWindow(QMainWindow):
    """Window, game loop and a stack of screens; the top one is active."""

    def __init__(self, bank, progress):
        super().__init__()
        self.bank, self.progress = bank, progress
        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.screens = []
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def push(self, screen):
        self.screens.append(screen)
        self.stack.addWidget(screen)
        self.stack.setCurrentWidget(screen)
        screen.setFocus()

    def pop(self):
        screen = self.screens.pop()
        self.stack.removeWidget(screen)
        screen.deleteLater()
        if self.screens:
            self.stack.setCurrentWidget(self.screens[-1])
            self.screens[-1].setFocus()

    def reset(self, screen):
        while self.screens:
            self.pop()
        self.push(screen)

    def _tick(self):
        dt = min(self.clock.restart() / 1000, 0.1)  # cap dt like Linux-Quiz
        if self.screens:
            self.screens[-1].tick(dt)
```

### A falling question

```python
# ui/arena/enemy_item.py
from PyQt5.QtCore import QRectF
from PyQt5.QtWidgets import QGraphicsObject


class EnemyItem(QGraphicsObject):
    """A falling code panel. Multi-blank questions take one hit per blank."""

    def __init__(self, question, x, renderer):
        super().__init__()
        self.question, self.renderer = question, renderer
        self.solved = {}          # blank index -> typed answer
        self.doomed = False
        self.pixmap = renderer.render(question, self.solved)
        self.setPos(x - self.pixmap.width() / 2, -self.pixmap.height())

    @property
    def next_blank(self):
        return next(i for i in range(len(self.question.template.blanks)) if i not in self.solved)

    def hit(self, answer):
        """Fill the current blank. Returns True when every blank is solved."""
        self.solved[self.next_blank] = answer
        self.prepareGeometryChange()
        self.pixmap = self.renderer.render(self.question, self.solved)
        self.update()
        return len(self.solved) == len(self.question.template.blanks)

    def boundingRect(self):
        return QRectF(self.pixmap.rect())

    def paint(self, painter, option, widget=None):
        painter.drawPixmap(0, 0, self.pixmap)
```

`renderer` (`ui/widgets/code_painter.py`) colours the code with `core/highlight.py`, draws it into a `QPixmap` with a monospace font, and outlines the active blank. In Build-Along project 3 you replace that highlighter with your own.

---

## 9. Project structure

```
CodeQuest/
├─ main.py                         # QApplication + GameWindow; standalone entry
├─ __main__.py                     # CLI: play | new-topic | validate | import-guides | stats
├─ settings.py                     # GameMode, MODES, colours, speeds, paths (like linux_quiz)
├─ embed.py                        # create_widget(parent, host) for MyCodeEditor (section 14)
├─ core/                           # NO Qt — pure Python, fully unit-tested
│  ├─ question.py                  # Kind, Question, Track, Topic
│  ├─ blanks.py                    # {? ?} templates: parse, fill, display
│  ├─ checker.py                   # is_correct() per kind, AST compare
│  ├─ question_bank.py             # load tracks, pools, Deck (requeue, difficulty, due-only)
│  ├─ highlight.py                 # tokenize-based highlighter (replaceable by yours)
│  ├─ lessons.py                   # Markdown cards → Lesson
│  ├─ leitner.py                   # spaced repetition
│  ├─ score.py, progress.py        # as in linux_quiz, keyed by question id
│  ├─ challenge_runner.py          # runs hidden tests in a subprocess, prints JSON
│  ├─ packs.py                     # discover, load, merge, migrate packs (section 13)
│  ├─ pack_markdown.py             # topic .md → lesson cards + questions
│  ├─ typing_session.py            # typing logic and stats (section 11)
│  ├─ typing_texts.py              # text sources: snippets, tokens, guides, files
│  └─ weak_spots.py                # per-token mistake statistics → practice texts
├─ ui/
│  ├─ window.py                    # GameWindow, screen stack, game loop
│  ├─ theme.py                     # colours/QSS; can load MyCodeEditor theme JSON
│  ├─ screens/
│  │  ├─ base.py                   # Screen(QWidget): tick(), back(), shortcuts
│  │  ├─ menu.py                   # title “>>> import code_quest”, modes, highscores
│  │  ├─ track_select.py           # track → topic lists with ticks/mastery
│  │  ├─ skill_map.py              # QGraphicsView prerequisite graph
│  │  ├─ arena.py                  # Arcade / Topic / Boss / Review
│  │  ├─ lesson.py                 # Learning mode & Build-Along
│  │  ├─ workshop.py               # code challenges
│  │  ├─ exam.py, review.py        # exam timer & grade; list of missed questions
│  │  ├─ pause.py, game_over.py
│  │  ├─ typing.py, typing_results.py  # Typing mode and its results screen
│  │  ├─ guides.py                 # Guide mode: chapter list → lesson screen
│  │  ├─ pack_studio.py            # review imported drafts, validation errors, play-test
│  │  └─ settings_screen.py        # volume, speed, “use my lexer”, free play, packs on/off
│  ├─ arena/ scene.py enemy_item.py player_item.py projectile.py particles.py
│  ├─ typing/ typing_view.py results_chart.py
│  └─ widgets/
│     ├─ code_view.py              # read-only QScintilla (or QPlainTextEdit) + blank markers
│     ├─ code_painter.py           # code → QPixmap for enemies
│     ├─ answer_input.py           # QLineEdit with >>> prompt and history
│     ├─ choice_bar.py, parsons_list.py, doc_panel.py, output_console.py, hud.py
├─ packs/
│  └─ core/                        # the built-in pack (section 13)
│     ├─ pack.toml                 # id, version, format, tracks
│     ├─ topics/<track>/<topic>.md # lesson cards + questions, one file per topic
│     ├─ questions/*.json          # bulk / generated questions
│     ├─ typing/*.py               # typing texts
│     ├─ projects/<project>/steps/*.py  # Build-Along templates
│     └─ challenges/<id>/ starter.py tests.py solution_reference.py
├─ importers/
│  ├─ guides.py                    # implementation guides → draft topics (section 12)
│  ├─ guide_formats.py             # CHAPTER/LESSON, "## Topic NN", guide-quiz, free-form
│  ├─ autoblank.py                 # choose good blanks in a code block
│  └─ diffquiz.py                  # OLD → NEW blocks → diff questions
├─ assets/ fonts/ sounds/ icons/
├─ tools/
│  ├─ validate_bank.py             # see section 10
│  ├─ mine_snippets.py             # blanks from MyCodeEditor/stdlib source
│  └─ generate_questions.py        # tokenize/docstring/output generators
├─ tests/                          # pytest for core/, pytest-qt for screens
└─ build_exe.ps1                   # PyInstaller, as in Pygame_Linux_Test
```

### Core code worth writing first

```python
# core/blanks.py
"""Code templates with blanks: payload = {?json?}.dumps(self.editor.{?text|toPlainText?}())"""
import re
from dataclasses import dataclass

BLANK = re.compile(r"\{\?(.+?)\?\}")  # "{?" never occurs in valid Python


@dataclass(frozen=True)
class Template:
    parts: tuple[str, ...]               # code around the blanks: len(blanks) + 1
    blanks: tuple[tuple[str, ...], ...]  # accepted answers per blank; the first is the solution

    def fill(self, given: dict[int, str] | None = None) -> str:
        """The code with every blank filled: given answers where present, else the solution."""
        given = given or {}
        out = [self.parts[0]]
        for i, aliases in enumerate(self.blanks):
            out += [given.get(i, aliases[0]), self.parts[i + 1]]
        return "".join(out)

    def display(self, solved: dict[int, str] | None = None, show_length=False):
        """Text for the screen, plus the (start, end) of every blank so the UI can draw boxes."""
        solved = solved or {}
        text, spans = self.parts[0], []
        for i, aliases in enumerate(self.blanks):
            hole = "_" * (len(aliases[0]) if show_length else 4)
            shown = solved.get(i, hole)
            spans.append((len(text), len(text) + len(shown)))
            text += shown + self.parts[i + 1]
        return text, spans


def parse(source: str) -> Template:
    parts, blanks, last = [], [], 0
    for match in BLANK.finditer(source):
        parts.append(source[last:match.start()])
        blanks.append(tuple(a.strip() for a in match.group(1).split("|")))
        last = match.end()
    parts.append(source[last:])
    return Template(tuple(parts), tuple(blanks))
```

```python
# core/checker.py
"""Answer checks per question kind. Qt-free."""
import ast
import re
import textwrap

from core.question import Kind

# A blank answer containing one of these could swallow the rest of the line
FORBIDDEN = re.compile(r"[#;\n]")


def squash(text: str) -> str:
    return " ".join(text.split())


def same_code(a: str, b: str) -> bool:
    """Same Python code, ignoring spacing, quote style and comments."""
    try:
        return ast.dump(ast.parse(textwrap.dedent(a))) == ast.dump(ast.parse(textwrap.dedent(b)))
    except SyntaxError:
        return False


def check_blank(question, index: int, given: str) -> bool:
    template = question.template
    given = given.strip()
    if squash(given) in {squash(a) for a in template.blanks[index]}:
        return True
    if not given or FORBIDDEN.search(given):
        return False
    # Accept any answer that makes the whole snippet the same program as the solution
    return same_code(template.fill({index: given}), template.fill())


def _literal(text: str):
    try:
        return repr(ast.literal_eval(text))  # repr: True and 1 stay different
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def check_output(question, given: str) -> bool:
    if squash(given) in {squash(a) for a in question.answers}:
        return True
    expected = _literal(question.answers[0])
    return expected is not None and _literal(given) == expected


def check_typed(question, given: str) -> bool:
    def norm(text):
        text = squash(text).removesuffix("()")
        return text.lower() if question.ignore_case else text
    return bool(given.strip()) and norm(given) in {norm(a) for a in question.answers}


def is_correct(question, given: str, index: int = 0) -> bool:
    match question.kind:
        case Kind.BLANK | Kind.LINE | Kind.DIFF:
            return check_blank(question, index, given)
        case Kind.RECALL:
            raise ValueError("recall cards are self-graded")
        case Kind.OUTPUT:
            return check_output(question, given)
        case Kind.CHOICE:
            return given == question.choices[0]
        case Kind.BUG:
            return given.strip() in question.answers
        case _:
            return check_typed(question, given)
```

```python
# core/challenge_runner.py — run as: python -I challenge_runner.py <challenge_dir>
"""Import tests.py (which imports solution.py), run every test_*, print JSON results."""
import importlib.util
import json
import sys
import traceback
from pathlib import Path

MARKER = "@@CODEQUEST@@"  # the learner's own prints may come before it


def main(folder: Path) -> None:
    sys.path.insert(0, str(folder))  # -I removed the script dir; add only the challenge dir
    results = []
    try:
        spec = importlib.util.spec_from_file_location("tests", folder / "tests.py")
        tests = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tests)
    except Exception as exc:  # syntax error in solution.py, missing name...
        results.append({"test": "import", "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    else:
        for name in sorted(n for n in dir(tests) if n.startswith("test_")):
            try:
                getattr(tests, name)()
                results.append({"test": name, "ok": True})
            except Exception as exc:
                frame = traceback.extract_tb(exc.__traceback__)[-1]
                results.append({"test": name, "ok": False, "error": f"{type(exc).__name__}: {exc}",
                                "file": Path(frame.filename).name, "line": frame.lineno})
    print(MARKER + json.dumps(results))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
```

The workshop screen starts this with `QProcess` (`python -I challenge_runner.py <dir>`) and kills it after 5 s with a `QTimer`, so an infinite loop in your solution never freezes the game. It then reads the line that starts with `MARKER`.

---

## 10. Content pipeline (where the questions come from)

Hand-writing hundreds of questions is the slowest part. Your implementation guides are the biggest source (section 12), and three generators add more. Their output goes to a `drafts/` folder inside a pack. You review it, then move the good questions into a track.

1. **`mine_snippets.py`** reads real code (MyCodeEditor, the stdlib, PyQt examples) with `tokenize`. It finds attribute calls on an allowlist (`json.dumps`, `re.compile`, `QTimer.singleShot`, `self.startStyling`…), cuts the line, and blanks the attribute. Your example `payload = json.dumps(self.renderer(self.editor.text()))` is exactly what it produces. Difficulty comes from how often the name occurs. Questions are tagged `"source": "MyCodeEditor:main.py:1234"`, so Learning mode can say “this line is in your editor”.
2. **`generate_questions.py`**:
   - `tokenize` questions: random small snippets → “token type of X?” / “how many tokens?”
   - docstring questions: `inspect` over chosen modules → show the first docstring line, ask for the name. This trains looking things up.
   - output questions: templates like `print({expr})`, run in a subprocess **at generation time**, never at play time.
3. **`validate_bank.py`** (also run in pytest) checks that:
   - ids are unique, kinds are known, topics exist, prerequisites have no cycles
   - every `blank`/`line` template filled with its solutions is valid Python (`ast.parse`), or is marked `"fragment": true`
   - every `output` question really prints its answer (run in a subprocess)
   - every challenge's tests fail on `starter.py` and pass on `solution_reference.py`

---

## 11. Typing mode

You type real Python code. The layout follows the conventions of minimalist typing tests: one centred column of text, nothing else while you type, and the results at the end.

> **Inspired by, not copied from, MonkeyType.** These conventions are common to the whole genre and are fine to use. MonkeyType's own themes, fonts, logo and exact layout are its identity, so don't copy them. Its code is GPL-3.0: copying any of it would force Code Quest to be GPL-3.0 as well. Use Code Quest's and MyCodeEditor's theme colours instead (section 9, `ui/theme.py`).

### Sub-modes

```python
@dataclass(frozen=True)
class TypingMode:
    key: str
    title: str
    blurb: str
    time_limit: float | None = None   # seconds; None = until the text ends
    source: str = "snippets"          # snippets | tokens | guides | editor_source | weak_spots | file
    memorize: float | None = None     # seconds the text is visible before it hides
    stats: bool = True


TYPING_MODES = (
    TypingMode("time", "Time", "Code lines against the clock (15 / 30 / 60 / 120 s).", time_limit=60),
    TypingMode("snippet", "Snippet", "One complete function or class, start to end."),
    TypingMode("tokens", "Tokens", "Warm-up: keywords, builtins, Qt and stdlib names.", source="tokens"),
    TypingMode("memory", "Memory", "Read the code, it disappears, type it from memory.", memorize=8),
    TypingMode("weak", "Weak spots", "Built from the tokens you mistype most.", source="weak_spots"),
    TypingMode("guides", "My guides", "Real code from your implementation guides.", source="guides"),
    TypingMode("zen", "Zen", "No timer, no stats. Just type.", stats=False),
)
```

**Text sources:** snippets in the packs, the code blocks of your guides, MyCodeEditor's own source files, the stdlib, and (when embedded) the file open in the editor. Long sources are cut at blank lines or at `def`/`class`, so you never type half a statement. Options can strip comments and docstrings.

### How it looks and feels

- A large monospace font. Only **three lines** are visible, and they scroll up as you finish a line.
- Untyped code is **dim but syntax-coloured** (from `core/highlight.py`, later from *your* lexer). Typed characters get full brightness. A wrong character turns the target red and underlines it.
- A **smoothly gliding caret**: a `QVariantAnimation` moves it over about 80 ms instead of jumping.
- Everything except the text fades out once you start typing. Only a small timer or progress counter stays.
- **Code-specific keys:** Enter types `\n`. With *auto-indent* (on by default, as in any editor) the next line's leading spaces are filled in for you and don't count toward WPM. Tab types up to 4 spaces. Ctrl+Backspace deletes a word. Ctrl+R restarts. Esc goes back to the menu.
- **Results screen:** big WPM and accuracy. Smaller: raw WPM, consistency, correct/wrong characters, time. A WPM-over-time chart with error marks (`QPainter`, `ui/typing/results_chart.py`). A **mistake heatmap per token** (`self.`, `__init__`, `):`…), with a *Practise these* button that starts a Weak-spots run.

### The logic (Qt-free, tested)

```python
# core/typing_session.py
"""One typing run: what was typed, what is correct, and the stats. Qt-free."""
from collections import Counter
from dataclasses import dataclass, field
from enum import IntEnum
from statistics import mean, pstdev


class CharState(IntEnum):
    UNTYPED = 0
    CORRECT = 1
    WRONG = 2


@dataclass
class TypingSession:
    target: str
    auto_indent: bool = True          # after Enter, leading spaces are typed for you
    typed: list[str] = field(default_factory=list)
    auto: set[int] = field(default_factory=set)        # indexes filled by auto-indent
    keystrokes: int = 0
    errors: int = 0                                     # wrong keystrokes, even if fixed later
    error_at: Counter = field(default_factory=Counter)  # target index -> mistakes there
    started: float | None = None
    finished: float | None = None
    samples: list[tuple[float, int]] = field(default_factory=list)  # (seconds, keystrokes)

    @property
    def pos(self) -> int:
        return len(self.typed)

    @property
    def done(self) -> bool:
        return self.pos >= len(self.target)

    def type(self, char: str, now: float) -> None:
        if self.done:
            return
        if self.started is None:
            self.started = now
        expected = self.target[self.pos]
        self.keystrokes += 1
        if char != expected:
            self.errors += 1
            self.error_at[self.pos] += 1
        self.typed.append(char)
        if char == expected == "\n" and self.auto_indent:
            while not self.done and self.target[self.pos] == " ":
                self.auto.add(self.pos)
                self.typed.append(" ")
        if self.done:
            self.finished = now

    def backspace(self) -> None:
        while self.typed and self.pos - 1 in self.auto:  # auto-indent goes as one unit
            self.auto.discard(self.pos - 1)
            self.typed.pop()
        if self.typed:
            self.typed.pop()

    def state(self, index: int) -> CharState:
        if index >= self.pos:
            return CharState.UNTYPED
        return CharState.CORRECT if self.typed[index] == self.target[index] else CharState.WRONG

    def sample(self, now: float) -> None:
        """Called once per second by the UI; feeds the chart and consistency."""
        if self.started is not None:
            self.samples.append((now - self.started, self.keystrokes))

    def _minutes(self, now: float) -> float:
        end = self.finished if self.finished is not None else now
        start = self.started if self.started is not None else end  # 0.0 is a valid start
        return max(end - start, 1e-6) / 60

    def wpm(self, now: float) -> float:
        """Correct characters you typed yourself / 5, per minute."""
        correct = sum(1 for i in range(self.pos)
                      if i not in self.auto and self.typed[i] == self.target[i])
        return correct / 5 / self._minutes(now)

    def raw_wpm(self, now: float) -> float:
        return self.keystrokes / 5 / self._minutes(now)

    def accuracy(self) -> float:
        return 100 * (self.keystrokes - self.errors) / self.keystrokes if self.keystrokes else 100.0

    def consistency(self) -> float:
        """100 = perfectly even pace. Based on keystrokes per one-second sample."""
        counts = [b - a for (_, a), (_, b) in zip(self.samples, self.samples[1:])]
        if len(counts) < 2 or mean(counts) == 0:
            return 100.0
        return max(0.0, 100 * (1 - pstdev(counts) / mean(counts)))
```

**Weak spots** (`core/weak_spots.py`): map each `error_at` index to the token that contains it (`tokenize` the target once). Add the counts to a per-token total in progress, then build practice texts from real lines that contain your worst tokens.

### The widget, and two Qt traps

`ui/typing/typing_view.py` is a plain `QWidget`. `paintEvent` lays the text out on a monospace grid (`QFontMetricsF.horizontalAdvance`), colours each character from `session.state(i)`, and draws the caret at its animated position.

- **Tab never arrives.** By default Qt uses Tab to move focus to the next widget. Override `focusNextPrevChild()` to return `False` and call `setFocusPolicy(Qt.StrongFocus)`.
- **Dead keys and IME.** Accents such as `^` or `´` and other compose keys arrive through `inputMethodEvent`, not `keyPressEvent`. Call `setAttribute(Qt.WA_InputMethodEnabled)` and handle `event.commitString()`, or `^` will never reach the session.

---

## 12. Your implementation guides as content

Your three folders hold **34 guides, about 150 000 lines**: `Implementation_Topics/` (18), `NewTopics/` (9), `ImplementationGuides/` (7). They already contain everything a lesson needs: explanations, runnable examples, documentation links, exercises with hints and solutions, knowledge checks, quiz data, and OLD → NEW code. The importer turns them into a pack, **`editor-guides`**.

### The formats it must understand

| Format | Found in | How it is recognised |
|---|---|---|
| **Chapter / Lesson / Step** | `Implementation_Topics/*`, `NewTopics/01–04`, the Topic-10 guide | `# CHAPTER NN`, `## LESSON NN.MM`, `### IMPLEMENTATION STEP NN.MM`, `## Practice exercises`, `## Knowledge check`, `## References` |
| **Topic collection** | `MyCodeEditor_63_Topic.md` (all 63 topics), the 30-topic guide, `CodeEditor_Implementation_11/12` | `## Topic NN: …` then `### 1. Topic explanation`, `### 2. Topic code`, `### 3. …`, and a `**Documentation used:**` list |
| **Interactive guide** | `MyCodeEditor_Learning_Guide_Interactive_Guides…` | first line `<!-- mycodeeditor-guide:1 -->`; `<!-- guide-quiz:1 {json} -->` quizzes; `<!-- checkpoint:id -->` tasks |
| **Free-form** | Bug Sweeper, Detachable Tabs, Compact Completion, Stage 01, the diagnostics audit | everything else: headings, code blocks and `<details>` only |

**Two traps, both checked on your files:**
- **Code blocks contain `#` lines.** Topic 37 has `# we are inside a docstring…` inside a code block. A naive heading regex turns that into a chapter.
- **The 63-topic guide uses 4-backtick fences** (four backticks, then `python`), which may contain 3-backtick lines.

So the splitter tracks the fence *character and length*, the rule your interactive-guide Chapter 02 teaches. This small version found all 63 topics and zero false headings across your guides:

```python
# importers/guide_formats.py
import re

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")


def split_sections(text: str):
    """[level, title, first_line, body_lines] per heading; '#' lines inside code fences are body."""
    sections, fence = [], None
    current = [0, "", 0, []]
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if fence:
            # Closes only with the same character, at least as long, and no info string
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                    and not match.group(2).strip():
                fence = None
        elif match:
            fence = match.group(1)
        elif heading := HEADING.match(line):
            sections.append(current)
            current = [len(heading.group(1)), heading.group(2), number, []]
            continue
        current[3].append(line)
    sections.append(current)
    return sections
```

### What becomes what

| Guide element | Code Quest content |
|---|---|
| `# CHAPTER NN` / `## Topic NN: …` | a topic `editor.tNN` in track 10, plus tags into tracks 4–9 (a mapping file, below) |
| `LESSON` sections, “Topic explanation”, “Understanding the problem” | `explain` cards in Guide mode |
| python blocks in lessons (“Runnable concept example”) | `example run` cards. Their output is captured **at import time** and becomes `output` questions |
| reference tables, “Documentation used”, “Explore documentation” | `docs` cards, and Docs-track questions (“Which page documents `customContextMenuRequested`?”) |
| `<!-- guide-quiz:1 -->` fields (`label`, `accepted`, `explanation`) | `typed` questions **directly**: same data, no guessing |
| “Knowledge check” lists (questions without answers) | `recall` cards that reveal the lesson paragraph with the answer |
| Exercises (Beginner / Intermediate / Challenge) with `<details>` Hint / Solution | Workshop tasks with hint and solution reveal. A solution with code → a `code` challenge draft |
| IMPLEMENTATION STEP **OLD → NEW** blocks | **`diff` questions**: show OLD, blank the tokens that changed in NEW |
| complete NEW files / “Topic code” | auto-blanked `blank`/`line` questions, `order` puzzles, and **Typing-mode texts** |
| `**Prerequisite:**` / “Install in order after Chapters 01–02” | the topic's `requires` |
| `- [ ] … <!-- checkpoint:id -->` | the lesson's checklist |

**`importers/diffquiz.py`**: `tokenize` both blocks, run `difflib.SequenceMatcher` on the token strings, and turn each `insert`/`replace` run in NEW into a `{? ?}` blank. That gives “Topic 37 changed this function. Fill in what's new.” Keep steps with at most about 6 changed spans, so it stays a puzzle and not a copy job.

**`importers/autoblank.py`** chooses blanks that can be *guessed*, never random local names. It prefers:
1. names the lesson prose puts in backticks (`` `startStyling` ``, `` `lastgroup` ``): those are the learning targets
2. stdlib and Qt API names (checked with `hasattr` on `re`, `ast`, `tokenize`, `PyQt5.QtCore`, …)
3. structural keywords (`yield`, `with`, `lambda`, `async`, `nonlocal`)

It skips names that occur only once in the snippet.

### Duplicates, mapping and reviewing

Several topics exist more than once: Topic 10 in three files, Topic 37 in both the 63-topic guide and the *Rewritten* guide. Exactly one source wins per topic, set in `importers/guides.toml`:

```toml
sources = [
  "C:/Users/DaSchuhbauer/MyCodeEditor/Implementation_Topics",
  "C:/Users/DaSchuhbauer/MyCodeEditor/NewTopics",
  "C:/Users/DaSchuhbauer/MyCodeEditor/ImplementationGuides",
]
# Higher wins when two files cover the same topic number
priority = ["*Rewritten*", "*Complete_Learning*", "*Chapter_Lesson*", "MyCodeEditor_63_Topic.md", "*"]
skip = ["CodeQuest_Design.md"]

[tags]   # topic number -> extra tracks
37 = ["lexer", "highlighting"]
45 = ["lexer", "highlighting"]
47 = ["pyqt", "docs"]
52 = ["pyqt", "docs"]
9  = ["parser", "pyqt"]        # folding uses scope/AST ranges
```

The importer writes **drafts** to `%APPDATA%/CodeQuest/packs/editor-guides/drafts/`, never straight into play. In the **Pack Studio** screen you Accept, Edit or Reject each draft, and see it exactly as it will appear in-game. Decisions are stored in `review.json` by a hash of the draft. Re-running the importer after you edit or add a guide keeps every decision and flags only new or changed drafts.

`Implementation_Topics/` and `NewTopics/` are in MyCodeEditor's `.gitignore`. They are personal, so the generated pack lives in your user folder, not in the Code Quest repo.

---

## 13. Content packs: expanding it continuously

All content lives in packs, and **adding content never needs a code change**.

```
packs/core/                       # ships with the game
packs/editor-guides/              # generated from your guides (user folder)
%APPDATA%/CodeQuest/packs/<id>/   # anything you add later
```

```toml
# pack.toml
id = "core"
title = "Code Quest core"
version = "1.4.0"     # bump when you add content: the menu then shows “New: 12 questions in Lexers”
format = 1            # pack file format; the loader migrates older formats
requires = []

[[tracks]]
id = "lexer"
title = "Lexers"
order = 4

[[extends]]           # a later pack can add topics to an existing track
track = "core:lexer"
```

### One Markdown file per topic: the authoring format

Lesson cards and questions live in the same file, so a new topic is one new file:

````markdown
---
id: lexer.regex
title: Regex tokenizers
track: lexer
requires: [lexer.tokens, python.regex]
tags: [re]
---

::: explain
A regex lexer joins one named group per token type into one pattern…
:::

::: example run
```python
import re
TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>[A-Za-z_]\w*)|(?P<OP>[-+*/()])|(?P<SKIP>\s+)")
print([(m.lastgroup, m.group()) for m in TOKEN_RE.finditer("x + 42")])
```
:::

::: blank id=finditer difficulty=2
Loop over every token match and get the name of the group that matched.
```python
for match in TOKEN_RE.{?finditer?}(source):
    kind = match.{?lastgroup?}
```
> finditer yields a Match per token; lastgroup is the name of the group that matched.
docs: https://docs.python.org/3/library/re.html#re.Match.lastgroup
:::

::: typed id=skip difficulty=1 ignore_case
Which group name in this lexer matches whitespace that is thrown away?
answers: SKIP
:::

::: choice id=order difficulty=2
Why must `NUMBER` come before `NAME` here… or must it?
- [ ] Python tries the groups from longest to shortest
- [x] It does not matter here: a NAME cannot start with a digit
- [ ] re sorts the groups alphabetically
> Alternation tries groups left to right, but these two can never match at the same position.
:::
````

- The global id is `<topic id>.<local id>`, e.g. `lexer.regex.finditer`. Progress is stored by this id, so **never rename ids**. Change the text instead.
- `docs:` lines become “look it up” links. `> ` lines are the explanation.
- JSON (section 4) is still accepted for bulk or generated questions in `questions/*.json`.
- The guide importer writes this same Markdown format, so a draft you accept is an ordinary topic file you can keep editing.

### The workflow for adding something

```powershell
python -m codequest new-topic parser.pratt        # scaffold packs/core/topics/parser/pratt.md
python -m codequest validate                      # also runs at start-up; errors show file:line
python -m codequest import-guides                 # after writing a new MyCodeEditor guide
python -m codequest stats                         # what needs content next
```

- **Hot reload:** a `QFileSystemWatcher` on the pack folders. Save a topic file and the game reloads it, with a *Play this topic* button. Invalid files don't crash the game; they show up in Pack Studio with the line number.
- **`stats`** lists questions per topic and kind, topics without a lesson, topics with fewer than 10 Arcade questions, and the questions you miss most (they need a better explanation). Use it to decide what to write next.
- **Content changes and progress:** each question stores a hash of its content. If you change a question, its Leitner box is kept but it is marked *updated* and comes up once in Review. Progress on deleted questions is kept and ignored.
- **Packs on/off** in Settings, and a *What's new* badge in the menu based on the last-seen `version`.
- **Drafting with Claude:** ask for a topic file in this format from a doc page or one of your guides. `validate` catches broken blanks and wrong answers before you play it.

The loop to aim for: **write a MyCodeEditor guide → `import-guides` → review in Pack Studio → it's in Arcade, Typing and Guide mode.** Every new editor feature then becomes a Code Quest topic too.

---

## 14. Embedding in MyCodeEditor

`embed.py` exposes one function and one small protocol, so Code Quest never imports MyCodeEditor:

```python
class Host(Protocol):
    def open_file(self, path: Path) -> None: ...      # Workshop / Build-Along open in the real editor
    def add_xp(self, amount: int) -> None: ...         # → CatController.add_xp
    def celebrate(self) -> None: ...                   # → power mode burst

def create_widget(parent=None, host: Host | None = None) -> QWidget: ...
```

In MyCodeEditor:
- a sidebar icon **Code Quest** (like `sidebar_labels`), opened as a tab in `DetachableTabView`, so it can sit on a second monitor
- commands in `CommandRegistry`: “Code Quest: Continue lesson”, “Quiz me on this file” (mines the open file), “Quiz me on <identifier under the cursor>”
- Workshop results as diagnostics through `ProviderBridge`, so failing tests show inline like Ruff errors
- Code Quest uses MyCodeEditor's theme JSON (`markdowneditor_assets/themes/*.json`) so both look the same

---

## 15. Milestones

Each milestone is playable on its own and teaches specific Python and Qt topics.

| # | Deliverable | You learn |
|---|---|---|
| M1 | `core/`: question, blanks, checker, **pack loader + topic Markdown format**, score, progress + pytest; `packs/core` with 40 questions in 3 tracks | dataclasses, `re`, `ast`, `tomllib`, parsing a small format, pytest |
| M2 | Window, screen stack, menu, track select; **Learning mode without animation** (code view, answer input, explanation) | `QMainWindow`, layouts, signals, `QStackedWidget`, QSS, QScintilla |
| M3 | **Typing mode**: session, typing view, caret animation, results chart, snippet & time modes | `paintEvent`, `QFontMetricsF`, `QVariantAnimation`, key and IME events, focus |
| M4 | **Arcade** arena: falling code panels, multi-blank hits, shots, particles, HUD, highscores, pause | `QGraphicsScene/View`, `QGraphicsObject`, `QTimer` |
| M5 | **Guide importer** (formats, splitter, guide-quiz, exercises, recall) + **Pack Studio** + hot reload | fence-aware parsing, `difflib`, `QFileSystemWatcher`, review UIs |
| M6 | Guide mode; `diff` and auto-blank questions; guide code in Typing mode | `tokenize`, `SequenceMatcher`, heuristics |
| M7 | Topic mode, Exam, Review + Leitner, weak-spots typing | reusing screens, `QSettings`, statistics |
| M8 | Lessons (Markdown cards, Run examples, doc panel), skill map | `QTextDocument.setMarkdown`, `QProcess`, `QWebEngineView` |
| M9 | Workshop + challenge runner, Boss fights | `QProcess` timeouts, parsing output |
| M10 | Generators, `stats` command; 300+ questions | `inspect`, code mining, CLI with `argparse` |
| M11 | Build-Along projects 1–6, “use my lexer” setting | your own lexer/parser/Cython in a real app |
| M12 | MyCodeEditor embedding, PyInstaller exe | plugins/protocols, packaging |

Start with **M1 + M2**. They are small and testable, and with them you can already learn from it. Typing mode (M3) comes early on purpose: it is small, fun, and you will use it daily.
