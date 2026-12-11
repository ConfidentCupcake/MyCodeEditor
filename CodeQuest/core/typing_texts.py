"""Texts for Typing mode: top-level functions and classes cut out of .py files. No Qt."""
import ast
import random
from pathlib import Path

FALLBACK = 'def hello(name):\n    return f"Hello, {name}!"'


def normalize(source: str) -> str:
    """Unix line ends, tabs as 4 spaces, no trailing spaces, no blank lines at the end."""
    lines = source.replace("\r\n", "\n").expandtabs(4).split("\n")
    return "\n".join(line.rstrip() for line in lines).strip("\n")


def chunks(source: str) -> list[str]:
    """Every top-level def or class, with its decorators, as one text. Raises SyntaxError."""
    source = normalize(source)
    tree = ast.parse(source)
    lines = source.split("\n")
    result = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = min([node.lineno] + [decorator.lineno for decorator in node.decorator_list])
            result.append("\n".join(lines[first - 1:node.end_lineno]))
    return result


def snippet_text(snippets: list[str], rng: random.Random) -> str:
    return rng.choice(snippets) if snippets else FALLBACK


def time_text(snippets: list[str], rng: random.Random, min_chars: int = 4000) -> str:
    """Shuffled snippets separated by a blank line, long enough for any time limit."""
    pool = snippets or [FALLBACK]
    text = ""
    while len(text) < min_chars:
        parts = rng.sample(pool, len(pool))     # every snippet once, in a new order
        text = "\n\n".join([text, *parts]) if text else "\n\n".join(parts)
    return text


def load_snippet_file(path: Path) -> list[str]:
    return chunks(path.read_text(encoding="utf-8"))