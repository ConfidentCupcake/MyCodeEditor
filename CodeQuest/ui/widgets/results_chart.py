"""WPM over time with error marks, painted with QPainter."""
import math

import settings as cfg
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QWidget


def chart_points(samples: list[tuple[float, int, int]]):
    """(seconds, average wpm, wpm in that second, new errors in that second) per sample."""
    points, previous = [], (0.0, 0, 0)
    for seconds, keystrokes, errors in samples:
        span = seconds - previous[0]
        if seconds <= 0 or span <= 0:
            continue
        average = keystrokes / 5 / (seconds / 60)
        current = (keystrokes - previous[1]) / 5 / (span / 60)
        points.append((seconds, average, current, errors - previous[2]))
        previous = (seconds, keystrokes, errors)
    return points


class ResultsChart(QWidget):
    def __init__(self, samples: list[tuple[float, int, int]], parent=None):
        super().__init__(parent)
        self.points = chart_points(samples)
        self.setMinimumHeight(200)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(cfg.PANEL))
        dim = QColor(cfg.DIM)
        if len(self.points) < 2:
            painter.setPen(dim)
            painter.drawText(QRectF(self.rect()), Qt.AlignCenter, "Not enough data for a chart")
            return
        plot = QRectF(self.rect()).adjusted(48, 28, -16, -28)
        max_seconds = self.points[-1][0]
        top_value = max(max(average, current) for _, average, current, _ in self.points)
        max_wpm = max(20, math.ceil(top_value / 20) * 20)   # round up to a multiple of 20

        def to_pixels(seconds: float, wpm: float) -> QPointF:
            return QPointF(plot.left() + seconds / max_seconds * plot.width(),
                           plot.bottom() - wpm / max_wpm * plot.height())

        # Grid and labels
        painter.setPen(QPen(QColor(cfg.BORDER), 1))
        for step in range(5):
            wpm = max_wpm * step / 4
            y = to_pixels(0, wpm).y()
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        painter.setPen(dim)
        for step in range(5):
            wpm = max_wpm * step / 4
            y = to_pixels(0, wpm).y()
            painter.drawText(QRectF(0, y - 10, plot.left() - 8, 20), Qt.AlignRight | Qt.AlignVCenter,
                             f"{wpm:.0f}")
        painter.drawText(QRectF(plot.left(), plot.bottom() + 4, plot.width(), 20), Qt.AlignRight,
                         f"{max_seconds:.0f} s")
        # The legend: each entry in the colour of its line
        x = plot.left()
        for text, colour in (("— average wpm", QColor(cfg.GREEN)), ("— wpm per second", dim),
                             ("× mistakes", QColor(cfg.RED))):
            painter.setPen(colour)
            painter.drawText(QPointF(x, 18), text)
            x += QFontMetricsF(painter.font()).horizontalAdvance(text) + 24

        # The two lines: thin and dim for each second, thick and green for the average
        for value_index, colour, width in ((2, dim, 1.0), (1, QColor(cfg.GREEN), 2.5)):
            path = QPainterPath(to_pixels(self.points[0][0], self.points[0][value_index]))
            for point in self.points[1:]:
                path.lineTo(to_pixels(point[0], point[value_index]))
            painter.setPen(QPen(colour, width))
            painter.drawPath(path)

        # A red cross on every second that had mistakes
        painter.setPen(QPen(QColor(cfg.RED), 2))
        for seconds, _, current, new_errors in self.points:
            if new_errors:
                centre = to_pixels(seconds, current)
                painter.drawLine(centre + QPointF(-4, -4), centre + QPointF(4, 4))
                painter.drawLine(centre + QPointF(-4, 4), centre + QPointF(4, -4))