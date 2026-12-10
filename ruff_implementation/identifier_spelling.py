# Inspect declared Python names; never treat the directory as a symbol resolver.
import ast
import io
import tokenize
from pathlib import Path

from ruff_implementation.spelling_core import IGNORED, SpellingResult, dictionary, pieces


def declared_tokens(source):
    """Yield unique NAME tokens associated with supported declarations.
    
    AST identifies writes, parameters, function/class names and self/cls
    attribute writes. Tokenize supplies exact character columns, avoiding AST's
    UTF-8 byte-column trap. Imported aliases and arbitrary object attributes
    are excluded: this inspection does not own external library vocabulary.
    An invalid Python snapshot raises SyntaxError; callers retire the result.
    """
    tree = ast.parse(source)
    tokens = [t for t in tokenize.generate_tokens(io.StringIO(source).readline) if t.type == tokenize.NAME]
    lines = source.splitlines()
    by_line = {}
    for token in tokens:
        by_line.setdefault(token.start[0], []).append(token)
    seen = set()
    for node in ast.walk(tree):
        name = None
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            name = node.id
        elif isinstance(node, ast.arg):
            name = node.arg
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = node.name
        elif (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store) and isinstance(node.value, ast.Name) and node.value.id in ('self', 'cls')):
            # The final attribute token may be on a later line than the receiver.
            line = node.end_lineno
            end = len(lines[line-1].encode()[:node.end_col_offset].decode())
            candidates = [t for t in by_line.get(line, ()) if t.string == node.attr and t.end[1] == end]
            for token in candidates:
                if token.start not in seen:
                    seen.add(token.start)
                    yield token
            continue
        if name is None or name in ('self', 'cls', '_') or (name.startswith('__') and name.endswith('__')):
            continue
        column = len(lines[node.lineno-1].encode()[:node.col_offset].decode())
        candidates = [t for t in by_line.get(node.lineno, ()) if t.string == name and t.start[1] >= column]
        if candidates:
            token = candidates[0]
            if token.start not in seen:
                seen.add(token.start)
                yield token
                
def inspect_identifiers(source, allow=frozenset(), known=None, cancelled=None, limit=500):
    """Return informational misspelling ranges for declaration components.
    
    Whole-name allow entries and component entries both work, case-isensitively.
    A one-letter component is ignore. Words are checked against either language;
    an English/German dictionary cannot determine whether a method exists.
    Duplicate ranges are removed by declared_tokens. At most limit findings are
    returned; the caller exposes truncation.
    """
    from concurrent.futures import CancelledError
    if known is None:
        spell = dictionary()
        known = lambda word: bool(spell.known([word]))
    accepted = IGNORED | {word.casefold() for word in allow}
    rows, cache = [], {}
    try: 
        for token in declared_tokens(source):
            if cancelled is not None and cancelled.is_set():
                raise CancelledError()
            if token.string.casefold() in accepted:
                continue
            for start, end, word in pieces(token.string):
                folded = word.casefold()
                if len(word) < 2 or folded in accepted:
                    continue
                if folded not in cache:
                    cache[folded] = bool(known(folded))
                if not cache[folded]:
                    rows.append((token.start[0]-1, token.start[1]+start, token.start[1]+end, word))
                    if len(rows) >= limit:
                        return SpellingResult(tuple(rows), limited=True)
    except (SyntaxError, tokenize.TokenError, IndentationError):
        return SpellingResult((), complete=False)
    return SpellingResult(tuple(rows))

def add_project_word(root: Path, word: str) -> bool:
    """Append one explicitly approved word to the existing project vocabulary.
    
    This runs only after a current diagnostic is selected by the user. Reject
    line breaks/control characters so a diagnostic cannot inject extra entries.
    Preserve existing comments and words. Return False if already present.
    OSError is surfaced to the UI. No source file is saved or renamed here.
    """
    word = word.strip().casefold()
    if not word or any(not (c.isalpha() or c == '_') for c in word):
        raise ValueError('Dictionary entries must contain letters or underscores')
    path = Path(root) / '.markdowneditor-spelling.txt'
    old = path.read_text(encoding='utf-8') if path.exists() else ''
    if word in{line.strip().casefold() for line in old.splitlines()}:
        return False
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(('\n' if old and not old.endswith('\n') else '') + word + '\n')
        return True
    
    
    
    
    
    
    
    
    
    
    
    
    



