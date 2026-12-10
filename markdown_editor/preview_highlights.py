# Syntax highlighting for fenced code blocks in the Markdown preview.
# 
# This runs AFTER bleach. Bleach therefore never has to allow <span> or class
# attributes written in the document: the only spans in the preview are made
# here, and every piece of code text is HTML-escaped before it is wrapped.
from __future__ import annotations

import html
import re

from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import STANDARD_TYPES, Token
from pygments.util import ClassNotFound

from markdown_editor.preview_style import css_colors

#Sanitized HTML of a fenced block that names a language, e.g. ```toml. 
_CODE_BLOCK = re.compile(
    r'<pre><code class="language-([A-Za-z0-9_+#.-]+)">(.*?)</code></pre>',
    re.DOTALL,
)

# Pygments token type -> theme style name. A subtype without its own entry
# uses its nearest listed parent: Token.Keyword also covers Keyword.Namespace. 
_THEME_KEYS = {
    Token.Keyword.Constant: 'constant',
    Token.Name.Builtin: 'builtins',
    Token.Name.Builtin.Pseudo: 'self_cls',
    Token.Name.Function: 'function_def',
    Token.Name.Function.Magic: 'magic_methods',
    Token.Name.Class: 'classes',
    Token.Name.Decorator: 'decorator',
    Token.Name.Namespace: 'module_name',
    Token.Name.Tag: 'keyword',
    Token.Name.Attribute: 'instance_field',
    Token.Name.Variable.Magic: 'magic_methods',
    Token.String: 'string',
    Token.String.Doc: 'docstring',
    Token.Number: 'numbers', 
    Token.Comment: 'comments',
    Token.Operator: 'operators',
    Token.Operator.Word: 'keyword',
    Token.Punctuation: 'brackets',
    Token.Generic.Heading: 'keyword',
    Token.Generic.Subheading: 'keyword',
    Token.Generic.Inserted: 'string',
    Token.Generic.Deleted: 'constants',
}


def _theme_key(token_type):
    """Walk up the token hirarchy until a type with a theme style is found."""
    while token_type is not Token:
        if token_type in _THEME_KEYS:
            return _THEME_KEYS[token_type]
        token_type = token_type.parent
    return None


_PYTHON_LANGUAGES = frozenset({"python", "py", "python3", "py3"})


def _highlight_with_editor_lexer(code: str) -> str:
    """Color Python with the editor's own lexer, so preview and editor match.
    
    The lexer counts UTF-8 bytes, and it styles bytes it does not recognise one
    at a time, which can cut a character such a "ö" into pieces. Each byte's 
    style is therefore stored first, and each character then takes the style
    of its first byte before the text is grouped into spans.
    """
    # Imported here: the lexer module loads Qt, the rest of this file does not.
    from python_editor.custompythonlexer import PYTHON_STYLE_NAMES, style_python_source
    
    source = code.encode("utf-8")
    byte_styles = bytearray(len(source))
    position = 0
    for length, style in style_python_source(source):
        byte_styles[position:position + length] = bytes((style,)) * length
        position += length
        
    runs: list[tuple[int, list[str]]] = []
    offset = 0
    for char in code:
        style = byte_styles[offset]
        offset += len(char.encode("utf-8"))
        if runs and runs[-1][0] == style:
            runs[-1][1].append(char)
        else:
            runs.append((style, [char]))
    return "".join(
        _span(f"tok-{PYTHON_STYLE_NAMES[style]}" if style else None, "".join(chars)) for style, chars in runs
    )
        
        

def _span(css_class: str | None, text: str) -> str:
    """Escape text and wrap it in a span only when it has a style class."""
    escaped = html.escape(text, quote=False)
    return f'<span class="{css_class}">{escaped}</span>' if css_class else escaped

def _highlight_with_pygments(language: str, code: str) -> str | None:
    """Return highlighted HTML, or None when Pygments has no such language."""
    try:
        lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        return None
    parts = []
    for token_type, text in lex(code, lexer):
        short = STANDARD_TYPES.get(token_type)
        while short is None and token_type is not Token:
            token_type = token_type.parent
            short = STANDARD_TYPES.get(token_type)
        parts.append(_span(f"pyg-{short}" if short else None, text))
    return "".join(parts)

def highlight_code_blocks(sanitized_html: str) -> str:
    """Color every fence block with a known language; leave the rest unchanged."""
    
    def replace(match: re.Match) -> str:
        language = match.group(1).lower()
        code = html.unescape(match.group(2))
        if language in _PYTHON_LANGUAGES:
            colored = _highlight_with_editor_lexer(code)
        else:
            colored = _highlight_with_pygments(language, code)
        if colored is None:
            return match.group(0)
        return f'<pre><code class="language-{language}">{colored}</code></pre>'
    return _CODE_BLOCK.sub(replace, sanitized_html)

def _declarations(body: dict) -> str:
    """CSS declarations for one theme style: color, weight anf italic."""
    parts = []
    color = css_colors(body.get("color"), "")
    if color:
        parts.append(f"color: {color};")
    font = body.get("font", {})
    if font.get("font-weight") in ("bold", "demibold", "extrabold", "black"):
        parts.append("font-weight: 600;")
    if font.get("italic"):
        parts.append("font-style: italic;")
    return " ".join(parts)

def code_css(styles: dict[str, dict]) -> str:
    """Build the code token rules from the styles returned by theme_styles()."""
    rules = []
    for token_type, short in STANDARD_TYPES.items():
        body = styles.get(_theme_key(token_type)) if short else None
        if body:
            rules.append(f"pre .pyg-{short} {{ {_declarations(body) } }}")
    
    from python_editor.custompythonlexer import PYTHON_STYLE_NAMES
    for name in PYTHON_STYLE_NAMES[1:]:
        if styles.get(name):
            rules.append(f"pre .tok-{name} {{ {_declarations(styles[name])} }}")
    return "\n".join(rules)
    
    