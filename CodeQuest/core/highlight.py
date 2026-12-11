"""A tiny Python highlighter: one colour category per character, found with tokenize. No Qt."""
import builtins
import io
import keyword
import token
import tokenize

BUILTINS = frozenset(name for name in dir(builtins) if not name.startswith("_"))
# Python 3.12 split f-strings into several tokens, 3.14 added t-strings; older versions lack the names
STRING_TYPES = frozenset({token.STRING} | {
    getattr(token, name) for name in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END",
                                      "TSTRING_START", "TSTRING_MIDDLE", "TSTRING_END")
    if hasattr(token, name)})
LAYOUT = frozenset({token.NEWLINE, token.NL, token.INDENT, token.DEDENT, token.COMMENT})


def _category(tok: tokenize.TokenInfo, previous: str) -> str | None:
    if tok.type in STRING_TYPES:
        return "string"
    if tok.type == token.COMMENT:
        return "comment"
    if tok.type == token.NUMBER:
        return "number"
    if tok.type == token.NAME:
        if previous in ("def", "class"):
            return "definition"
        if previous == "@":
            return "decorator"
        if keyword.iskeyword(tok.string):
            return "keyword"
        if tok.string in BUILTINS:
            return "builtin"
    if tok.type == token.OP and tok.string == "@":
        return "decorator"
    return None


def categories(source: str) -> list[str]:
    """One category per character of source: "text", "keyword", "string", ..."""
    result = ["text"] * len(source)
    line_starts = [0] + [i + 1 for i, char in enumerate(source) if char == "\n"]
    previous = ""
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            category = _category(tok, previous)
            if category is not None:
                begin = line_starts[tok.start[0] - 1] + tok.start[1]
                end = line_starts[tok.end[0] - 1] + tok.end[1]
                result[begin:end] = [category] * (end - begin)
            if tok.type not in LAYOUT:
                previous = tok.string
    except (tokenize.TokenError, SyntaxError):
        pass  # incomplete code: keep the colours found up to the error
    return result