"""Read one topic file: TOML front matter between +++ lines, then ::: blocks.

    +++
    id = "lexer.regex"
    title = "Regex tokenizers"
    track = "lexer"
    requires = ["lexer.tokens"]
    +++

    ::: explain
    Markdown text.
    :::

    ::: blank id=finditer difficulty=2
    The prompt.
    ```python
    for match in TOKEN_RE.{?finditer?}(source):
    ```
    > The explanation.
    docs: https://docs.python.org/3/library/re.html
    :::
"""
import ast
import re
import shlex
import textwrap
import tomllib
from pathlib import Path

from core.question import Card, Kind, Question, Topic

FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
CHOICE_ITEM = re.compile(r"^- \[([ xX])\] (.+)$")
CARD_KINDS = ("explain", "example")


class PackError(Exception):
    """A problem in a content file; with the place where it is."""
    def __init__(self, path: Path, line: int, message: str):
        super().__init__(f"{path.name}:{line}: {message}")
        self.path, self.line, self.message = path, line, message
        

def load_topic(path: Path) -> Topic:
    lines = path.read_text(encoding="utf-8").splitlines()
    meta, first_body_line = _front_matter(path, lines)
    cards = []
    for number, kind, attributes, body in _blocks(path, lines, first_body_line):
        if kind in CARD_KINDS:
            cards.append(Card(kind, _card_text(kind, body)))
        else:
            question = _question(path, number, kind, attributes, body, meta["id"], meta["track"])
            cards.append(Card("question", question=question))
    return Topic(meta["id"], meta["title"], meta["track"], tuple(meta.get("requires", ())),
                 tuple(cards), path)


def _front_matter(path: Path, lines: list[str]) -> tuple[dict, int]:
    """Parse the TOML between the first two +++ lines. Returns (data, index of the next line)."""
    if not lines or lines[0].strip() != "+++":
        raise PackError(path, 1, "a topic file must start with a +++ line")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "+++"), None)
    if end is None:
        raise PackError(path, 1, "the front matter is not closed with +++")
    try:
        meta = tomllib.loads("\n".join(lines[1:end]))
    except tomllib.TOMLDecodeError as exc:
        raise PackError(path, 2, f"front matter: {exc}") from exc
    for key in ("id", "title", "track"):
        if not isinstance(meta.get(key), str) or not meta[key]:
            raise PackError(path, 1, f"the front matter needs a text value for {key!r}")
    if not all(isinstance(item, str) for item in meta.get("requires", [])):
        raise PackError(path, 1, "requires must be a list of topic ids")
    return meta, end + 1


def _blocks(path: Path, lines: list[str], start: int):
    """Yield (line number, kind, attributes, body lines) for every ::: block."""
    current, fence = None, None
    for number, line in enumerate(lines[start:], start + 1):
        if current is None:
            if not line.strip():
                continue
            if not line.startswith(":::"):
                raise PackError(path, number, "text outside a ::: block")
            words = shlex.split(line[3:])
            if not words:
                raise PackError(path, number, "::: needs a block kind, e.g. ::: explain")
            current = (number, words[0], _attributes(words[1:]), [])
            continue
        match = FENCE.match(line)
        if fence:
            # A fence closes only with the same character, at least as long, without info text
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                    and not match.group(2).strip():
                fence = None
        elif match:
            fence = match.group(1)
        elif line.strip() == ":::":
            yield current
            current = None
            continue
        current[3].append(line)
    if current is not None:
        raise PackError(path, current[0], "this block is not closed with :::")


def _attributes(words: list[str]) -> dict[str, str | bool]:
    """id=finditer difficulty=2 ignore_case -> {"id": "finditer", "difficulty": "2", "ignore_case": True}"""
    attributes = {}
    for word in words:
        key, sep, value = word.partition("=")
        attributes[key] = value if sep else True
    return attributes


def _card_text(kind: str, body: list[str]) -> str:
    if kind == "example":
        # The code inside the fence, without the fence lines
        code = [line for line in body if not FENCE.match(line)]
        return "\n".join(code).strip("\n")
    return "\n".join(body).strip()


def _question(path, number, kind_name, attributes, body, topic_id, track) -> Question:
    try:
        kind = Kind(kind_name)
    except ValueError:
        raise PackError(path, number, f"unknown block kind {kind_name!r}") from None
    local_id = attributes.get("id")
    if not isinstance(local_id, str) or not local_id:
        raise PackError(path, number, "a question needs id=...")
    try:
        difficulty = int(attributes.get("difficulty", 1))
    except ValueError:
        raise PackError(path, number, "difficulty must be 1, 2 or 3") from None

    prompt, explanation, answers, choices, docs, code = [], [], [], [], [], []
    correct, fence, has_code = None, None, False
    for line in body:
        match = FENCE.match(line)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                    and not match.group(2).strip():
                fence = None
            else:
                code.append(line)
            continue
        if match:
            if has_code:
                raise PackError(path, number, "a question can have only one code block")
            fence, has_code = match.group(1), True
        elif line.startswith(">"):
            explanation.append(line[1:].removeprefix(" "))
        elif line.startswith("docs:"):
            docs.append(line[5:].strip())
        elif line.startswith("answers:"):
            answers += [answer.strip() for answer in line[8:].split("|") if answer.strip()]
        elif item := CHOICE_ITEM.match(line):
            if item.group(1) != " ":
                if correct is not None:
                    raise PackError(path, number, "only one choice can be marked [x]")
                correct = len(choices)
            choices.append(item.group(2).strip())
        else:
            prompt.append(line)
    if correct is not None:
        choices.insert(0, choices.pop(correct))  # the correct choice is stored first

    question = Question(
        id=f"{topic_id}.{local_id}", kind=kind, topic=topic_id, track=track,
        difficulty=difficulty, prompt="\n".join(prompt).strip(),
        explanation="\n".join(explanation).strip(), answers=tuple(answers),
        code="\n".join(code), choices=tuple(choices), docs=tuple(docs),
        ignore_case=bool(attributes.get("ignore_case")),
        fragment=bool(attributes.get("fragment")), line=number)
    problem = _problem(question, correct)
    if problem:
        raise PackError(path, number, f"{question.id}: {problem}")
    return question


def _problem(question: Question, correct: int | None) -> str | None:
    """What is wrong with a question, or None if it is playable."""
    if question.difficulty not in (1, 2, 3):
        return "difficulty must be 1, 2 or 3"
    match question.kind:
        case Kind.TYPED | Kind.OUTPUT:
            if not question.answers:
                return "needs an 'answers:' line"
            if question.kind is Kind.OUTPUT and not question.code:
                return "an output question needs a code block"
        case Kind.CHOICE:
            if len(question.choices) < 2 or correct is None:
                return "needs at least two '- [ ]' choices and one '- [x]'"
        case Kind.RECALL: 
            if not question.explanation:
                return "a recall question needs the answer passage as '> ' lines"
        case Kind.BLANK | Kind.LINE:
            blanks = question.template.blanks
            if not blanks:
                return "the code needs at least one {?...?} blank"
            if question.kind is Kind.LINE and len(blanks) != 1:
                return "a line question has exactly one blank"
            if not question.fragment:
                try:
                    ast.parse(textwrap.dedent(question.template.fill()))
                except SyntaxError as exc:
                    return f"the solution is not valid Python ({exc.msg}); add 'fragment' if intended"
    return None









