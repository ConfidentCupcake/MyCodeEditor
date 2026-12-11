"""Read the parts of a guide section: prose paragraphs, code blocks and guide-quiz comments."""
import json
import re
from dataclasses import dataclass

from importers.guide_formats import FENCE, Section, closes

QUIZ_START = "<!-- guide-quiz:1"
LIST_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+(.+)$")


@dataclass
class CodeBlock:
    lang: str                 # the info string's first word: "python", "powershell", ""
    code: str
    line: int                 # line of the opening fence
    label: str                # the last prose line before the fence, e.g. "**OLD**"


@dataclass
class QuizField:
    line: int
    label: str
    accepted: tuple[str, ...]
    explanation: str


def code_blocks(section: Section) -> list[CodeBlock]:
    blocks, fence, label, start, code, lang = [], None, "", 0, [], ""
    for number, line in section.numbered():
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                blocks.append(CodeBlock(lang, "\n".join(code), start, label))
                fence = None
            else:
                code.append(line)
        elif match:
            fence, start, code = match.group(1), number, []
            words = match.group(2).split()
            lang = words[0].lower() if words else ""
        elif line.strip():
            label = line.strip()
    return blocks


def prose_lines(section: Section):
    """(line number, text) of the lines outside code fences, HTML comments and <details> blocks."""
    fence, comment, details = None, False, 0
    for number, line in section.numbered():
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        stripped = line.strip()
        if comment:
            comment = "-->" not in stripped
            continue
        if stripped.startswith("<!--"):
            comment = "-->" not in stripped
            continue
        if stripped.startswith("<details"):
            details += 1
        if details:
            details -= stripped.startswith("</details>")
            continue
        yield number, line


def paragraphs(section: Section) -> list[tuple[int, str]]:
    """Prose paragraphs as (first line, text). Lines that only introduce a code block are dropped."""
    result, lines, first = [], [], 0
    for number, line in [*prose_lines(section), (0, "")]:
        if line.strip():
            if not lines:
                first = number
            lines.append(line.rstrip())
            continue
        text = "\n".join(lines).strip()
        lines = []
        if text and not text.endswith(":") and not text.startswith(":::"):
            result.append((first, text))
    return result


def quizzes(section: Section) -> list[QuizField]:
    """Fields of every top-level <!-- guide-quiz:1 {json} --> comment in the section."""
    fields, fence, data, start = [], None, None, 0
    for number, line in section.numbered():
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                fence = None
            continue
        if match and data is None:
            fence = match.group(1)
            continue
        stripped = line.strip()
        if data is None and stripped.startswith(QUIZ_START):
            data, start = [stripped[len(QUIZ_START):]], number
        elif data is not None:
            data.append(stripped)
        if data is not None and stripped.endswith("-->"):
            text = "\n".join(data).removesuffix("-->")
            fields += _quiz_fields(text, start)
            data = None
    return fields


def _quiz_fields(text: str, line: int) -> list[QuizField]:
    try:
        quiz = json.loads(text)
    except json.JSONDecodeError:
        return []
    result = []
    for entry in quiz.get("fields", []) if isinstance(quiz, dict) else []:
        label, accepted = entry.get("label"), entry.get("accepted")
        if isinstance(label, str) and isinstance(accepted, list) and accepted \
                and all(isinstance(answer, str) for answer in accepted):
            result.append(QuizField(line, label.strip(), tuple(a.strip() for a in accepted),
                                    str(entry.get("explanation", "")).strip()))
    return result


def questions_in(section: Section) -> list[tuple[int, str]]:
    """List items that end with '?', as (line, text): a knowledge check."""
    result = []
    for number, line in prose_lines(section):
        if item := LIST_ITEM.match(line):
            text = item.group(1).strip().strip("*").strip()
            if text.endswith("?"):
                result.append((number, text))
    return result