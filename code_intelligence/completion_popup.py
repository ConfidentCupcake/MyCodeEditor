# Non-activating, scrollable completion and signature widgets for Python.
from html import escape

from PyQt5.QtCore import QAbstractListModel, QModelIndex, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPalette
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QTextBrowser,
    QVBoxLayout,
)

from code_intelligence.completion_data import signature_html


class CompletionModel(QAbstractListModel):
    """Store immutable suggestions plus a per-result cache of lazy details."""
    def __init__(self, parent=None):
        """Start empty; all mutations happen on the GUI thread."""
        super().__init__(parent)
        self.items = ()
        self.details = {}
        
    
    def rowCount(self, parent=QModelIndex()):
        """Flat list models have rows only at the root, never under an item."""
        return 0 if parent.isValid() else len(self.items)
    
    
    def data(self, index, role=Qt.DisplayRole):
        """Supply accessible text to Qt and structured records to our delegate."""
        if not index.isValid() or not 0 <= index.row() < len(self.items):
            return None
        item = self.items[index.row()]
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            detail = self.details.get(item.ordinal)
            return detail.signatures[0] if detail and detail.signatures else item.name
        
        if role == Qt.UserRole:
            return item, self.details.get(item.ordinal)
        return None
    
    
    def reset_items(self, items):
        """Replace one result set atomically and discard its old detail cache."""
        self.beginResetModel()
        self.items = items
        self.details = {}
        self.endResetModel()
        
        
    def put_details(self, detail):
        """Update one matching row without resetting selection or scroll position."""
        for row, item in enumerate(self.items):
            if item.ordinal == detail.ordinal:
                old = self.details.get(item.ordinal)
                if old and old.documented and not detail.documented:
                    return # A row preview must not erase an already resolved docstring.
                self.details[item.ordinal] = detail
                index = self.index(row)
                self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.UserRole])
                return
    
    
class CompletionDelegate(QStyledItemDelegate):
    """Paint a type badge, name/signature and owner using the widgets palette."""
    ROW_HEIGHT = 46
    
    def sizeHint(self, option, index):
        """Keep uniform rows so keyboard paging and lazy visible-row bounds agree."""
        return QSize(390, self.ROW_HEIGHT)
    
    
    def paint(self, painter, option, index):
        """Draw only plain text; source text is never interpreted as rich markup."""
        item, detail = index.data(Qt.UserRole)
        selected = bool(option.state & QStyle.State_Selected)
        painter.save()
        
        background = QPalette.Highlight if selected else QPalette.Base
        foreground = QPalette.HighlightedText if selected else QPalette.Text
        
        painter.fillRect(option.rect, option.palette.brush(background))
        painter.setPen(option.palette.color(foreground))
        
        badge = option.rect.adjusted(6, 11, 0, -11)
        badge.setWidth(24)
        painter.drawRoundedRect(badge, 5, 5)
        painter.drawText(badge, Qt.AlignCenter, item.kind[:1].upper())
        
        rect = option.rect.adjusted(38, 3, -8, -3)
        first = detail.signatures[0] if detail and detail.signatures else item.name
        metrics = option.fontMetrics
        painter.drawText(rect.left(), rect.top() + metrics.ascent(),
                         metrics.elidedText(first, Qt.ElideRight, rect.width()))
        second = detail.owner if detail and detail.owner else item.kind
        painter.drawText(rect.left(), rect.bottom() - 2,
                         metrics.elidedText(second, Qt.ElideLeft, rect.width()))
        painter.restore()


def place_popup(widget, point, width, height):
    """Fit a top-level popup to the available screen near the caret.

    Prefer below the caret; use above it when the screen bottom would clip.
    The desktop coordinates may be negative on a monitor left of the primary.
    """
    screen = QApplication.screenAt(point) or QApplication.primaryScreen()
    area = screen.availableGeometry()
    width, height = min(width, area.width()), min(height, area.height())
    x = max(area.left(), min(point.x(), area.right() - width + 1))
    y = point.y()
    if y + height > area.bottom() + 1:
        y = point.y() - height - 24
    y = max(area.top(), min(y, area.bottom() - height + 1))
    widget.setGeometry(x, y, width, height)
    widget.show()
    widget.raise_()


class CompletionPopup(QFrame):
    """One window contains the list and its documentation; typing stays in editor."""
    selected = pyqtSignal()
    accepted = pyqtSignal()
    visible_rows_changed = pyqtSignal()

    def __init__(self, editor):
        """Build both panes and relay user actions, without calling Jedi."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.Box)
        self.model = CompletionModel(self)
        self.list = QListView(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(CompletionDelegate(self.list))
        self.list.setUniformItemSizes(True)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.docs = QTextBrowser(self)
        self.docs.setFocusPolicy(Qt.NoFocus)
        self.docs.setOpenLinks(False)
        self.docs.setOpenExternalLinks(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.docs, 1)
        self.list.selectionModel().currentChanged.connect(lambda *_: self.selected.emit())
        self.list.clicked.connect(lambda _: self.accepted.emit())
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.visible_rows_changed.emit())

    def show_items(self, items, point):
        """Install the current result and select its first entry for documentation."""
        self.model.reset_items(items)
        self.docs.setPlainText('Select a suggestion to load its documentation.')
        place_popup(self, point, 820, 330)
        self.list.setCurrentIndex(self.model.index(0))

    def current_item(self):
        """Return the selected record, or None while the model is empty/resetting."""
        row = self.list.currentIndex().row()
        return self.model.items[row] if 0 <= row < len(self.model.items) else None

    def move_selection(self, offset):
        """Move/clamp keyboard selection and scroll it into view."""
        if not self.model.items:
            return
        row = max(0, min(len(self.model.items) - 1, self.list.currentIndex().row() + offset))
        index = self.model.index(row)
        self.list.setCurrentIndex(index)
        self.list.scrollTo(index)

    def wanted_rows(self):
        """Return selected row first, then uncached visible rows, capped at eight."""
        current = self.current_item()
        wanted = []
        if current:
            detail = self.model.details.get(current.ordinal)
            if detail is None or not detail.documented:
                wanted.append(current.ordinal)
        for row, item in enumerate(self.model.items):
            rect = self.list.visualRect(self.model.index(row))
            if rect.intersects(self.list.viewport().rect()) and item.ordinal not in self.model.details:
                if item.ordinal not in wanted:
                    wanted.append(item.ordinal)
            if len(wanted) >= 8:
                break
        return tuple(wanted)

    def show_details(self):
        """Render cached selected documentation safely; preserve its original spacing."""
        item = self.current_item()
        detail = self.model.details.get(item.ordinal) if item else None
        if not detail or not detail.documented:
            self.docs.setPlainText('Loading documentation…')
            return
        heading = '\n'.join(detail.signatures) or item.name
        self.docs.setHtml('<pre>' + escape(heading) + '</pre><p>' + escape(detail.owner)
                          + '</p><pre>' + escape(detail.documentation or 'No documentation available.') + '</pre>')

    def apply_editor_theme(self, editor):
        """Use the existing lexer font/paper/text; do not modify source styling."""
        font = QFont(editor.font())
        font.setPointSize(max(9, font.pointSize() - 1))
        self.setFont(font)
        palette = QPalette(editor.palette())
        lexer = getattr(editor, 'py_lexer', None)
        if lexer:
            palette.setColor(QPalette.Base, lexer.defaultPaper())
            palette.setColor(QPalette.Window, lexer.defaultPaper())
            palette.setColor(QPalette.Text, lexer.defaultColor())
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        self.list.setPalette(palette)
        self.docs.setPalette(palette)


class ParameterPopup(QFrame):
    """Scroll through all inferred call signatures and their active arguments."""
    def __init__(self, editor):
        """Create a persistent non-activating window; ownership belongs to editor."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.Box)
        self.browser = QTextBrowser(self)
        self.browser.setFocusPolicy(Qt.NoFocus)
        self.browser.setOpenLinks(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.browser)

    def show_signatures(self, signatures, point, completion_popup):
        """Show safe HTML; the bold active parameter updates on the next analysis."""
        self.setFont(completion_popup.font())
        self.browser.setPalette(completion_popup.docs.palette())
        self.browser.setHtml(signature_html(signatures))
        place_popup(self, point, 620, 170)