"""OLD -> NEW code becomes a blank question: every changed run of tokens in NEW is a blank."""
import ast
import io
import textwrap
import tokenize
from difflib import SequenceMatcher

SKIP = {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER, tokenize.COMMENT}


def tokens(code: str) -> list[tokenize.TokenInfo]:
    """The meaningful tokens of code; layout and comments do not count as changes."""
    return [tok for tok in tokenize.generate_tokens(io.StringIO(code).readline) if tok.type not in SKIP]


def diff_template(old: str, new: str, max_spans: int = 6, max_lines: int = 25) -> str | None:
    """NEW with {?...?} around what changed, or None if it would not make a fair puzzle."""
    old, new = textwrap.dedent(old).strip("\n"), textwrap.dedent(new).strip("\n")
    if not new or new.count("\n") >= max_lines or "{?" in new or "?}" in new:
        return None
    try:
        old_tokens, new_tokens = tokens(old), tokens(new)
    except (tokenize.TokenError, SyntaxError):
        return None
    matcher = SequenceMatcher(None, [t.string for t in old_tokens], [t.string for t in new_tokens],
                              autojunk=False)
    starts = [0]
    for line in new.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    first_on_line, last_on_line = {}, {}
    for index, tok in enumerate(new_tokens):
        first_on_line.setdefault(tok.start[0], index)
        last_on_line[tok.end[0]] = index
    spans = []
    for op, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if op not in ("insert", "replace"):
            continue
        first, last = new_tokens[j1], new_tokens[j2 - 1]
        if first_on_line.get(first.start[0]) == j1 and last_on_line.get(last.end[0]) == j2 - 1:
            continue                         # whole new lines: shown, nobody could guess them
        if first.start[0] != last.end[0]:
            return None                      # a change across lines is a copy job, not a blank
        begin = starts[first.start[0] - 1] + first.start[1]
        end = starts[last.end[0] - 1] + last.end[1]
        if end - begin > 40 or "|" in new[begin:end]:
            return None
        spans.append((begin, end))
    if not 1 <= len(spans) <= max_spans:
        return None
    out, last = [], 0
    for begin, end in spans:
        out += [new[last:begin], "{?", new[begin:end], "?}"]
        last = end
    out.append(new[last:])
    return "".join(out)


def is_complete_python(code: str) -> bool:
    try:
        ast.parse(textwrap.dedent(code))
    except SyntaxError:
        return False
    return True