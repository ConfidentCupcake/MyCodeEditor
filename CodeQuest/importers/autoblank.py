"""Choose blanks in a code block that can be guessed: never names the snippet defines itself."""
import ast
import builtins
import importlib
import io
import keyword
import textwrap
import tokenize
from functools import cache

STRUCTURAL = {"yield", "with", "lambda", "async", "await", "nonlocal", "global"}
API_MODULES = ("re", "ast", "tokenize", "json", "os", "pathlib", "collections", "dataclasses",
               "functools", "itertools", "subprocess", "difflib", "PyQt5.QtCore", "PyQt5.QtGui",
               "PyQt5.QtWidgets", "PyQt5.Qsci")


@cache
def api_names() -> tuple[frozenset[str], frozenset[str]]:
    """(names a module offers, attribute names of their classes), for the modules above."""
    top, members = set(dir(builtins)), set()
    for name in API_MODULES:
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        for attribute in dir(module):
            top.add(attribute)
            value = getattr(module, attribute, None)
            if isinstance(value, type):
                members.update(dir(value))
    public = {name for name in top | members if not name.startswith("_") and len(name) >= 3}
    return frozenset(top & public), frozenset(members & public)


def defined_names(tree: ast.AST) -> set[str]:
    """Functions, classes, parameters and assigned names: local choices nobody can guess."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            names.add(node.attr)
    return names


def autoblank(code: str, targets: set[str], max_blanks: int = 4) -> str | None:
    """code with up to max_blanks {?...?} blanks, or None if fewer than two good ones exist."""
    code = textwrap.dedent(code).strip("\n")
    if "{?" in code or "?}" in code:
        return None
    try:
        tree = ast.parse(code)
        toks = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (SyntaxError, tokenize.TokenError):
        return None
    local = defined_names(tree)
    top, members = api_names()
    starts = [0]
    for line in code.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    found: dict[str, tuple[int, int, int]] = {}      # name -> (priority, begin, end); first use only
    for index, tok in enumerate(toks):
        if tok.type != tokenize.NAME or tok.string in found or tok.string in local:
            continue
        before = toks[index - 1].string if index else ""
        owner = toks[index - 2].string if index > 1 else ""
        if tok.string in targets:
            priority = 1
        elif before == "." and owner != "self" and tok.string in members:
            priority = 2
        elif before != "." and tok.string in top and not keyword.iskeyword(tok.string):
            priority = 2
        elif tok.string in STRUCTURAL:
            priority = 3
        else:
            continue
        begin = starts[tok.start[0] - 1] + tok.start[1]
        found[tok.string] = (priority, begin, begin + len(tok.string))
    chosen = sorted(sorted(found.values())[:max_blanks], key=lambda item: item[1])
    if len(chosen) < 2:
        return None
    out, last = [], 0
    for _priority, begin, end in chosen:
        out += [code[last:begin], "{?", code[begin:end], "?}"]
        last = end
    out.append(code[last:])
    return "".join(out)