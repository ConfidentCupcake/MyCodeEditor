# Pure popup geometry and safe, theme-colored Python signature rendereing.
import io
import keyword
import tokenize
from html import escape

from PyQt5.QtCore import QRect, QSize


def safe_popup_rect(area, line, anchor_x, wanted, minimum=40):
    """Fit a popup wholly above/below the cursor's complete screen row.
    
    ``area`` is a screen's available rectangle; ``line`` is the actual caret
    row in global Qt coordinates. Both can have negative coordinates. Return
    None if neither side has ``minimum`` pixels. Never clamp across the row.
    Qt rectangles include their bottom/right pixels, hence the +1 arithmetic.
    """
    gap = 4
    below = QRect(area.left(), max(area.top(), line.bottom() + 1 + gap), area.width(), max(0, area.bottom () - max(area.top(), line.bottom() + 1 + gap) + 1 ))
    above_bottom = min(area.bottom(), line.top() - gap - 1)
    above = QRect(area.left(), area.top(), area.width(), max(0, above_bottom - area.top() + 1))
    band = below if below.height() >= wanted.height() else max((below, above), key=lambda r: r.height()) 
    if band.height() < minimum or band.width() < minimum:
        return None
    width = min(wanted.width(), band.width())
    height = min(wanted.height(), band.height())
    x = max(band.left(), min(anchor_x, band.right() - width + 1))
    y = band.top() if band == below else band.bottom() - height + 1
    return QRect(x, y, width, height)


def beside_rect(area, line, occupied, wanted):
    """Place documentation beside the list in its safe vertical band.
    
    Try right, then left. Hide documentation (None) if neither side leaves
    at least 220 pixels. Its height is bounded so it cannot cross the caret
    row even when the completion list is above that row.
    """
    for left, right in ((occupied.right() + 9, area.right()), (area.left(), occupied.left() - 9)):
        width = min(wanted.width(), right - left + 1)
        if width < 220:
            continue
        x = left if left > occupied.right() else right - width + 1
        rect = safe_popup_rect(area, line, x, QSize(width, wanted.height()), 60)
        if rect is not None and not rect.intersects(occupied):
            return rect
    return None
    
    
def signature_markup(text, colors):
    """Escape source and color lexical tokens using the current lexer palette.
    
    This is presentation of s short signature, not demantic analysis. NAME
    tokens following the def/class use their respective colors; other names use
    the parameter/default color. Incomplete signatures fall back safely.
    No signatures text is ever accepted as HTML or executed.
    """
    foreground = colors.get('default', '#eeeeee')
    def wrap(body):
        """Give even whitespace and fallback text a foreground."""
        return f'<span style="color:{foreground}">{body}</span>'
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return wrap(escape(text))
    offsets = [0]
    for line in text.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    result, cursor, previous = [], 0, ''
    for token in tokens:
        if token.type in (tokenize.ENDMARKER, tokenize.ENCODING, tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT):
            continue
        start = offsets[min(token.start[0] - 1, len(offsets) - 1)] + token.start[1]
        end = offsets[min(token.end[0] - 1, len(offsets) - 1)] + token.end[1]
        result.append(escape(text[cursor:start]))
        style = 'default'
        if token.type == tokenize.STRING:
            style = 'string'
        elif token.type == tokenize.NUMBER:
            style = 'numbers'
        elif token.type == tokenize.OP:
            style = 'operators'
        elif token.type == tokenize.NAME:
            style = ('keyword' if keyword.iskeyword(token.string) else
                'classes' if previous == 'class' else
                'function_def' if previous == 'def' or text[end:].lstrip().startswith('(')
                else 'parameters')
        color = colors.get(style, foreground)
        result.append(f'<span style="color:{color}">{escape(token.string)}</span>')
        cursor, previous = end, token.string
    result.append(escape(text[cursor:]))
    return wrap(''.join(result))
        
        
       