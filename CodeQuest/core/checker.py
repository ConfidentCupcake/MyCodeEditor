# Decide whether an answer is correct. One function per question kind. No Qt.TabError
import ast
import re
import textwrap

from core.question import Kind, Question

# An answer containing one of these could comment out or end the rest of the line
FORBIDDEN = re.compile(r"[#;\n]")


def squash(text: str) -> str:
    """Collapse all runs of whitespace to one space and trim both ends."""
    return " ".join(text.split())

def same_code(a: str, b: str) -> bool:
    """True if a and b are the same Python, program, ignore spacing, quote style and comments."""
    try:
        tree_a = ast.parse(textwrap.dedent(a))
        tree_b = ast.parse(textwrap.dedent(b))
    except SyntaxError:
        return False
    return ast.dump(tree_a) == ast.dump(tree_b)

def check_blank(question: Question, index: int, given: str) -> bool:
    template = question.template
    given = given.strip()
    if squash(given) in {squash(alias) for alias in template.blanks[index]}:
        return True
    if not given or FORBIDDEN.search(given) or question.fragment:
        return False
    # Any answer that turn the whole snippet into the same program as the solution is right
    return same_code(template.fill({index: given}), template.fill())


def _literal(text: str) -> str | None:
    """repr() of a Python literal, or None. repr keeps True and 1 different."""
    try:
        return repr(ast.literal_eval(text.strip()))
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None
    
def check_output(question: Question, given: str) -> bool:
    if squash(given) in {squash(answer) for answer in question.answers}:
        return True
    expected = _literal(question.answers[0])
    return expected is not None and _literal(given) == expected


def check_typed(question: Question, given: str) -> bool:
    def norm(text: str) -> str:
        text = squash(text).removesuffix("()")
        return text.lower() if question.ignore_case else text

    return bool(given.strip()) and norm(given) in {norm(answer) for answer in question.answers}


def is_correct(question: Question, given: str, index: int = 0) -> bool:
    """index is the blank number for blank and line questions."""
    match question.kind:
        case Kind.BLANK | Kind.LINE:
            return check_blank(question, index, given)
        case Kind.OUTPUT:
            return check_output(question, given)
        case Kind.CHOICE:
            return given == question.choices[0]
        case Kind.RECALL:
            return False
        case _:
            return check_typed(question, given)


def solution(question: Question, index: int = 0) -> str:
    """The answer shown when the player gives up."""
    match question.kind:
        case Kind.BLANK | Kind.LINE:
            return question.template.blanks[index][0]
        case Kind.CHOICE:
            return question.choices[0]
        case Kind.RECALL:
            return question.explanation
        case _:
            return question.answers[0]
    