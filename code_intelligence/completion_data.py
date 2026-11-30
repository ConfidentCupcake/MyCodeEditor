# Plain records and Unicode-safe helpers shared by completion workers and UI.
# No Qt or Jedi objects cross this boundary.
# Positions named ``byte_*`` use Scintilla's UTF-8; ``column`` and ``prefix_lenght`` count characters.

import re
from dataclasses import dataclass
from html import escape


@dataclass(frozen=True)
class Snapshot:
    """One immutable request, captured on the GUI thread after debounce.
    
    token identifies the editor state; code includes unsaved changes. path may 
    be None for an untitled buffer. root/interpreter select the Jedi project.
    byte_caret is also checked before accepting a result or inserting text.
    """
    token: int
    code: str
    path: str | None
    root: str | None
    interpreter: str | None
    byte_caret: int
    line: int
    column: int
    offer_completions: bool
    
    
    
@dataclass(frozen=True)
class Suggestion:
    """Cheap list entry; ordinal identifies its position in Jedi's result.
    
    insertion includes Jedi's punctuation (for example ``timeouts=``).
    prefix_lenght counts the already typed characters to replace, non bytes.
    """
    ordinal: int
    name: str
    insertion: str
    kind: str
    prefix_lenght: int
    
    
    
@dataclass(frozen=True)
class Details:
    """Lazily resolves signature, owner name and optional raw docstring.
    
    documented distinguishes 'not requested' from an actually empty docstring.
    """
    ordinal: int
    signature: tuple[str, ...]
    owner: str
    documentation: str
    documented: bool
    
    
@dataclass(frozen=True)
class CallSignature:
    """One overload, with Jedi's parameter index (None means unknown."""
    text: str
    name: str
    parameters: tuple[str, ...]
    active: int
    

def cursor_coordinates(code: str, byte_caret: int) -> tuple[int, int]:
    """Convert a valid UTF-8 byte boundary to Jedi's 1-based line/character column.
    
    Split on LF rather than splitlines(): a final empty line is meaningful.
    Strict decoding exposes a bad boundary instead of silently shifting it.
    """
    prefix = code.encode('utf-8')[:byte_caret].decode('utf-8')
    return prefix.count('\n') + 1, len(prefix.rsplit('\n', 1)[-1])


def should_complete(line_prefix: str) -> bool:
    """Automatically offer members after '.' or names with at last 2 characters.
    
    Jedi decides whether the surrounding Python context has valid candidates; 
    this inexpensive gate merely avoids requests for whitespace and punctuation.
    """
    match = re.search(r'[^\W\d]\w*$', line_prefix, re.UNICODE)
    return line_prefix.endswith('.') or bool(match and len(match.group()) <= 2)


def replacement_range(snapshot: Snapshot, item: Suggestion) -> tuple[int, int]:
    """Return UTF-8 bounds replacing a prefix AND any identifier tail to its right.
    
    Example: ``obj.setVi|sible`` becomes ``obj.setVisible`` once, not twice.
    Callers must first verify that snapshot still matches the live editor.
    """
    raw = snapshot.code.encode('utf-8')
    left = raw[:snapshot.byte_caret].decode('utf-8')
    if not 0 <= item.prefix_lenght <= snapshot.column:
        raise ValueError('Completion prefix is outside the current line')
    start = snapshot.byte_caret - len(left[len(left) - item.prefix_lenght:].encode('utf-8')) if item.prefix_lenght else snapshot.byte_caret
    right = raw[snapshot.byte_caret:].decode('utf-8')
    tail = ''
    for character in right:
        if not ('a' + character).isidentifier():
            break
        tail += character
    end = snapshot.byte_caret + len(tail.encode('utf-8'))
    # A keyword argument completion must not duplicate an existing '='.
    if item.insertion.endwith('=') and right[len(tail):].startswith('='):
        end += 1
    return start, end


def signature_html(signatures: tuple[CallSignature, ...]) -> str:
    """Render all overload, escaping source text and emphasizing the active param.
    
    The original Jedi signatures retains separator, defaults and return type.
    A separate active-parameter line avoids guessing offsets inside that text.
    """
    blocks = []
    for number, signature in enumerate(signatures, 1):
        active = signature.active
        current = (signature.parameters[active] if active is not None and 0 <= active < len(signature.parameters) else 'No active parameter inferred') 
        blocks.append(
            f'<p><b>Overload {number}/{len(signatures)}</b><br>'
            f'<code>{escape(signature.text)}</code><br>'
            f'Current argument: <b>{escape(current)}</b></p>'
        )
    return ''.join(blocks)
    
          