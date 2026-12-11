# Code templates with blanks.ellipsis
#
# A blank is written inline as {?answer|alias?}, for example
#   payload = {?json?}.dumps(self.editor.{?text|toPlainText?}()) 
# 
# The first alias is the solution. "{?" never occurs in valid Python, as a blank 
# cannot be confused with a dict, a set, a f-string brace or a dunder name.callable
import re
from dataclasses import dataclass

BLANK = re.compile(r"\{\?(.+?)\?\}")

@dataclass(frozen=True)
class Template:
    parts: tuple[str, ...]
    blanks: tuple[tuple[str, ...], ...]
    
    def fill(self, given: dict[int, str] | None = None) -> str:
        """The code with every blank filled: given answer where present, else the solution."""
        given = given or {}
        out = [self.parts[0]]
        for index, aliasses in enumerate(self.blanks):
            out += [given.get(index, aliasses[0]), self.parts[index + 1]]
        return "".join(out)
    
    def display(self, solved: dict[int, str] | None = None) -> tuple[str, list[tuple[int, int]]]:
        """Text for the screen, plus (start, end) character offsets of every blank."""
        solved = solved or {}
        text, spans = self.parts[0], []
        for index in range(len(self.blanks)):
            shown = solved.get(index, "____")
            spans.append((len(text), len(text) + len(shown)))
            text += shown + self.parts[index + 1]
        return text, spans
    

def parse(source: str) -> Template:
    """Split source at every {?...?} into the code parts and the accepted answers."""
    parts, blanks, last = [], [], 0
    for match in BLANK.finditer(source):
        parts.append(source[last:match.start()])
        blanks.append(tuple(alias.strip() for alias in match.group(1).split("|")))
        last = match.end()
    parts.append(source[last:])
    return Template(tuple(parts), tuple(blanks))