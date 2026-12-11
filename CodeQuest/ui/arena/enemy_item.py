"""A falling code panel in the Arcade scene. Multi-blank questions take one hit per blank."""
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QGraphicsItem, QGraphicsObject

import settings as cfg
from core.arcade import Enemy
from core.highlight import categories
from core.question import Kind
from ui.theme import code_font

PAD = 12.0
MIN_WIDTH, MAX_WIDTH = 320.0, 820.0


class EnemyItem(QGraphicsObject):
    def __init__(self, enemy: Enemy):
        super().__init__()
        self.enemy = enemy
        self.targeted = False
        self.code_font = code_font(10)
        self.text_font = QFont(QApplication.font())
        self.text_font.setPointSize(10)
        # Qt keeps the painted panel as a pixmap; moving it does not repaint the text
        self.setCacheMode(QGraphicsItem.DeviceCoordinateCache)
        self.size = QRectF()
        self.relayout()

    def relayout(self) -> None:
        """Measure everything again (after a hit the code is longer or shorter)."""
        question = self.enemy.question
        self.header = f"{question.kind.value}  " + "★" * question.difficulty
        self.prompt = question.prompt.replace("`", "") or "What does this print?"
        if question.kind in (Kind.BLANK, Kind.LINE):
            self.code, self.spans = question.template.display(self.enemy.solved)
        else:
            self.code, self.spans = question.code, []
        self.colours = [QColor(cfg.SYNTAX[c]) for c in categories(self.code)]
        self.choice_lines = [f"{number}  {text.replace('`', '')}"
                             for number, text in enumerate(self.enemy.choices, 1)]

        code_metrics = QFontMetricsF(self.code_font)
        text_metrics = QFontMetricsF(self.text_font)
        self.advance = code_metrics.horizontalAdvance("M")
        self.code_line_height = code_metrics.lineSpacing()
        self.code_ascent = code_metrics.ascent()
        lines = self.code.split("\n") if self.code else []
        widest = max([len(line) for line in lines + self.choice_lines] or [0])
        width = min(max(MIN_WIDTH, widest * self.advance + 2 * PAD), MAX_WIDTH)
        inner = width - 2 * PAD
        self.header_height = text_metrics.lineSpacing()
        self.prompt_height = text_metrics.boundingRect(
            QRectF(0, 0, inner, 10_000), Qt.TextWordWrap, self.prompt).height()
        code_height = len(lines) * self.code_line_height
        choices_height = len(self.choice_lines) * self.code_line_height
        height = PAD + self.header_height + 4 + self.prompt_height + 8 + code_height \
            + (8 if choices_height else 0) + choices_height + PAD
        # The bounding rectangle changes: Qt must be told before, or it leaves stale pixels
        self.prepareGeometryChange()
        self.size = QRectF(0, 0, width, height)
        self.update()

    def boundingRect(self) -> QRectF:
        return self.size.adjusted(-2, -2, 2, 2)   # room for the border pen

    def set_targeted(self, targeted: bool) -> None:
        if targeted != self.targeted:
            self.targeted = targeted
            self.update()

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        border = QColor(cfg.GREEN if self.targeted else cfg.BORDER)
        painter.setPen(QPen(border, 2))
        painter.setBrush(QColor(cfg.PANEL))
        painter.drawRoundedRect(self.size, 8, 8)

        inner = self.size.width() - 2 * PAD
        y = PAD
        painter.setFont(self.text_font)
        painter.setPen(QColor(cfg.DIM))
        painter.drawText(QRectF(PAD, y, inner, self.header_height), Qt.AlignLeft, self.header)
        y += self.header_height + 4
        painter.setPen(QColor(cfg.TEXT))
        painter.drawText(QRectF(PAD, y, inner, self.prompt_height), Qt.TextWordWrap, self.prompt)
        y += self.prompt_height + 8

        # Blanks first, as boxes behind the text: the active one green, the others yellow
        for number, (start, end) in enumerate(self.spans):
            if number in self.enemy.solved:
                continue
            line, column = self.code.count("\n", 0, start), start - (self.code.rfind("\n", 0, start) + 1)
            colour = QColor(cfg.GREEN if number == self.enemy.step else cfg.YELLOW)
            colour.setAlpha(90)
            painter.fillRect(QRectF(PAD + column * self.advance, y + line * self.code_line_height,
                                    (end - start) * self.advance, self.code_line_height), colour)
        painter.setFont(self.code_font)
        line, column = 0, 0
        for index, char in enumerate(self.code):
            if char == "\n":
                line, column = line + 1, 0
                continue
            x = PAD + column * self.advance
            if x + self.advance <= self.size.width() - PAD / 2:   # a too-long line is cut off
                painter.setPen(self.colours[index])
                painter.drawText(QPointF(x, y + line * self.code_line_height + self.code_ascent), char)
            column += 1
        if self.code:
            y += (self.code.count("\n") + 1) * self.code_line_height + 8

        painter.setPen(QColor(cfg.BLUE))
        for number, text in enumerate(self.choice_lines):
            painter.drawText(QPointF(PAD, y + number * self.code_line_height + self.code_ascent), text)