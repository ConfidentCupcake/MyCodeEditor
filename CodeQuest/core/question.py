# The content model: questions, lesson cards, topics and tracks. Pure data, np Qt."""
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path

from core.blanks import Template, parse


class Kind(StrEnum):
    TYPED = "typed"     # type a short answer
    CHOICE = "choice"   # pick one of several answer
    BLANK = "blank"     # fill the {?...?} blanks in a code snippet
    LINE = "line"       # type one missing line of a code snippet
    OUTPUT = "output"   # predict what a snippet print
    RECALL = "recall"   # answer in your head, reveal the passage, grade yourself
    

@dataclass(frozen=True)
class Question:
    id: str                             # "<topic id>.<local id>", stable forever
    kind: Kind
    topic: str
    track: str
    difficulty: int = 1                 # 1 easy .. 3 hard
    prompt: str = ""                    # Markdown
    explanation: str = ""               # Markdown, shown after answering
    answers: tuple[str, ...] = ()        # typed / output
    code: str = ""                      # snippet; blank and line questions contains {?...?}
    choices: tuple[str, ...] = ()       # the first one is the correct one
    docs: tuple[str, ...] = ()          # documentation links
    ignore_case: bool = False
    fragment: bool = False              # the code is not a complete Python program
    line: int = 0                       # line in the topic file, for error messages
    
    @cached_property
    def template(self) -> Template:
        return parse(self.code)
    
    @property
    def steps(self) -> int:
        """How many answers the question needs: one per blank, otherwise one."""
        if self.kind in (Kind.BLANK, Kind.LINE):
            return len(self.template.blanks)
        return 1

@dataclass(frozen=True)
class Card:
    kind: str                           # "explain", "example" or "question"
    text: str = ""                      # Markdown (explain) or code (example)
    question: Question | None = None
    

@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    track: str
    requires: tuple[str, ...]
    cards: tuple[Card, ...]
    path: Path
    
    @property
    def questions(self) -> tuple[Question, ...]:
        return tuple(card.question for card in self.cards if card.question is not None)
    

@dataclass(frozen=True)
class Track:
    id: str
    title: str
    order: int


    