"""Read-only Python code with highlighted blanks, built on QScintilla."""
from PyQt5.Qsci import QsciLexerPython, QsciScintilla
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

import settings as cfg
from ui.theme import code_font

# Token colours on the dark panel
COLOURS = {
    QsciLexerPython.Keyword: "#ff7b72",
    QsciLexerPython.ClassName: "#f0883e",
    QsciLexerPython.FunctionMethodName: cfg.BLUE,
    QsciLexerPython.Number: "#79c0ff",
    QsciLexerPython.SingleQuotedString: "#a5d6ff",
    QsciLexerPython.DoubleQuotedString: "#a5d6ff",
    QsciLexerPython.TripleSingleQuotedString: "#a5d6ff",
    QsciLexerPython.TripleDoubleQuotedString: "#a5d6ff",
    QsciLexerPython.SingleQuotedFString: "#a5d6ff",
    QsciLexerPython.DoubleQuotedFString: "#a5d6ff",
    QsciLexerPython.Comment: cfg.DIM,
    QsciLexerPython.CommentBlock: cfg.DIM,
    QsciLexerPython.Decorator: "#d2a8ff",
}

class CodeView(QsciScintilla):
    def __init__(self, parent=None):
        super().__init__(parent)
        font = code_font(12)
        # Not "self.lexer": QsciScintilla already has a method lexer()
        self.python_lexer = QsciLexerPython(self)
        self.python_lexer.setDefaultFont(font)
        self.python_lexer.setFont(font)
        self.python_lexer.setDefaultPaper(QColor(cfg.PANEL))
        self.python_lexer.setPaper(QColor(cfg.PANEL))
        self.python_lexer.setColor(QColor(cfg.TEXT))
        for style, colour in COLOURS.items():
            self.python_lexer.setColor(QColor(colour), style)
        self.setLexer(self.python_lexer)
        
        self.setUtf8(True)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCaretWidth(0)
        self.setMarginLineNumbers(0, True)
        self.setMarginWidth(0, "000")
        self.setMarginWidth(1, 0) # no symbol margin
        self.setMarginsBackgroundColor(QColor(cfg.BG))
        self.setMarginsForegroundColor(QColor(cfg.DIM))
        # Scintilla assumes 2000 px wide lines; track the real width instead, so the 
        # horizontal scroll bar only appears when a line really is too long
        self.SendScintilla(QsciScintilla.SCI_SETSCROLLWIDTH, 1)
        self.SendScintilla(QsciScintilla.SCI_SETSCROLLWIDTHTRACKING, True)
        
        # Indicators paint boxes over text ranges: Scintilla hands out free numbers
        self.blank_indicator = self.indicatorDefine(QsciScintilla.StraightBoxIndicator)
        self.active_indicator = self.indicatorDefine(QsciScintilla.StraightBoxIndicator)
        self.setIndicatorForegroundColor(self._translucent(cfg.YELLOW), self.blank_indicator)
        self.setIndicatorForegroundColor(self._translucent(cfg.GREEN), self.active_indicator)

    @staticmethod
    def _translucent(colour: str) -> QColor:
        """The box colour at 40 % opacity, so the text inside stays readable."""
        result = QColor(colour)
        result.setAlpha(100)
        return result

    def show_code(self, text: str, spans=(), active: int | None = None) -> None:
        """Show text; mark each (start, end) character span, the active one in green."""
        self.setText(text)
        for number, (start, end) in enumerate(spans):
            indicator = self.active_indicator if number == active else self.blank_indicator
            line_from, index_from = self._line_index(text, start)
            line_to, index_to = self._line_index(text, end)
            self.fillIndicatorRange(line_from, index_from, line_to, index_to, indicator)
        lines = min(text.count("\n") + 1, 16)
        scroll_bar = self.horizontalScrollBar().sizeHint().height()  # room in case a line is long
        self.setFixedHeight(lines * self.textHeight(0) + scroll_bar + 6)

    @staticmethod
    def _line_index(text: str, offset: int) -> tuple[int, int]:
        """A character offset in text -> (line, character index in that line)."""
        line = text.count("\n", 0, offset)
        index = offset - (text.rfind("\n", 0, offset) + 1)
        return line, index
        