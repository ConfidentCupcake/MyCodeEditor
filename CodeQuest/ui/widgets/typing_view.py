"""The Typing mode text: three lines of code, coloured per character, with a gliding caret."""
import time

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter
from PyQt5.QtWidgets import QWidget

import settings as cfg
from core.highlight import categories
from core.typing_session import CharState, TypingSession
from ui.theme import code_font

VISIBLE_LINES = 3
UNTYPED_ALPHA = 110   # untyped code: its syntax colour, but dim


class TypingView(QWidget):
    started = pyqtSignal()    # the first keystroke of a run
    finished = pyqtSignal()   # the last character of the text was typed

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(code_font(22))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_InputMethodEnabled)   # dead keys and IMEs may send inputMethodEvent
        self.clock = time.monotonic                   # tests may replace it
        self.session: TypingSession | None = None
        self.colours: list[QColor] = []
        self.grid: list[tuple[int, int]] = []         # index -> (column, line)
        self.lines: list[str] = []
        self.counter = ""                             # time left or progress, above the text
        self.caret = QPointF(0, 0)                    # in columns and lines, animated
        self.scroll = 0.0                             # first visible line, animated
        self.caret_animation = QVariantAnimation(self)
        self.caret_animation.setDuration(80)
        self.caret_animation.valueChanged.connect(self._set_caret)
        self.scroll_animation = QVariantAnimation(self)
        self.scroll_animation.setDuration(150)
        self.scroll_animation.valueChanged.connect(self._set_scroll)

    def start(self, session: TypingSession) -> None:
        self.session = session
        self.colours = [QColor(cfg.SYNTAX[category]) for category in categories(session.target)]
        self.lines = session.target.split("\n")
        self.grid = [(column, line) for line, text in enumerate(self.lines)
                     for column in range(len(text) + 1)]     # + 1: the "\n" at the end of each line
        self.caret_animation.stop()
        self.scroll_animation.stop()
        self.caret, self.scroll = QPointF(0, 0), 0.0
        self.update()

    def set_counter(self, text: str) -> None:
        if text != self.counter:
            self.counter = text
            self.update()

    # --- input -----------------------------------------------------------------
    def keyPressEvent(self, event) -> None:
        session = self.session
        if session is None or session.done:
            super().keyPressEvent(event)
            return
        control = bool(event.modifiers() & Qt.ControlModifier)
        alt = bool(event.modifiers() & Qt.AltModifier)
        text = event.text()
        if event.key() == Qt.Key_Backspace:
            if control:
                session.delete_word()
            else:
                session.backspace()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._type("\n")
        elif event.key() == Qt.Key_Tab:
            pass  # auto-indent types the indentation; Tab must not move the focus either
        elif text and text.isprintable() and (alt or not control):
            # AltGr arrives as Ctrl+Alt on Windows; plain Ctrl+letter is a shortcut, not text
            for char in text:
                self._type(char)
        else:
            super().keyPressEvent(event)
            return
        self._moved()

    def inputMethodEvent(self, event) -> None:
        text = event.commitString()
        if text and self.session is not None and not self.session.done:
            for char in text:
                self._type(char)
            self._moved()
        event.accept()

    def focusNextPrevChild(self, next_child: bool) -> bool:
        return False  # keep Tab for typing instead of moving the focus

    def _type(self, char: str) -> None:
        first = self.session.started is None
        self.session.type_char(char, self.clock())
        if first and self.session.started is not None:
            self.started.emit()

    def _moved(self) -> None:
        """Glide the caret (and the lines) to the new position, then repaint."""
        column, line = self.grid[min(self.session.pos, len(self.grid) - 1)]
        self._animate(self.caret_animation, self.caret, QPointF(column, line))
        self._animate(self.scroll_animation, self.scroll, float(max(0, line - 1)))
        self.update()
        if self.session.done:
            self.finished.emit()

    @staticmethod
    def _animate(animation: QVariantAnimation, start, end) -> None:
        animation.stop()
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.start()

    def _set_caret(self, value: QPointF) -> None:
        self.caret = value
        self.update()

    def _set_scroll(self, value: float) -> None:
        self.scroll = value
        self.update()

    # --- painting --------------------------------------------------------------
    def sizeHint(self) -> QSize:
        metrics = QFontMetricsF(self.font())
        return QSize(int(metrics.horizontalAdvance("M") * 80),
                     int(metrics.lineSpacing() * (VISIBLE_LINES + 2)))   # + the counter line

    def paintEvent(self, event) -> None:
        if self.session is None:
            return
        painter = QPainter(self)
        painter.setFont(self.font())
        metrics = QFontMetricsF(self.font())
        advance = metrics.horizontalAdvance("M")   # a monospace font: every character is this wide
        line_height = metrics.lineSpacing()
        widest = max(len(line) for line in self.lines) + 1
        left = max(0.0, (self.width() - widest * advance) / 2)
        top = (self.height() - VISIBLE_LINES * line_height) / 2 + line_height / 2
        painter.setPen(QColor(cfg.YELLOW))
        painter.drawText(QPointF(left, top - line_height + metrics.ascent()), self.counter)
        painter.setClipRect(QRectF(0, top, self.width(), VISIBLE_LINES * line_height))

        session, red = self.session, QColor(cfg.RED)
        first = int(self.scroll)
        index = sum(len(line) + 1 for line in self.lines[:first])   # index of the first visible character
        for line_number in range(first, min(first + VISIBLE_LINES + 1, len(self.lines))):
            text = self.lines[line_number]
            y = top + (line_number - self.scroll) * line_height
            for column, char in enumerate(text + "\n"):
                if index >= len(session.target):
                    break
                state = session.state(index)
                x = left + column * advance
                if state is CharState.WRONG:
                    painter.setPen(red)
                    painter.fillRect(QRectF(x, y + line_height - 3, advance, 2), red)   # underline
                else:
                    colour = QColor(self.colours[index])
                    if state is CharState.UNTYPED:
                        colour.setAlpha(UNTYPED_ALPHA)
                    painter.setPen(colour)
                if char not in " \n":
                    painter.drawText(QPointF(x, y + metrics.ascent()), char)
                index += 1

        caret_x = left + self.caret.x() * advance
        caret_y = top + (self.caret.y() - self.scroll) * line_height
        painter.fillRect(QRectF(caret_x - 1, caret_y + 2, 2, line_height - 4), QColor(cfg.YELLOW))