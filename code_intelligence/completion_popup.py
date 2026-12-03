"""Compact non-activating completion, documentation and parameter windows."""
from html import escape

from PyQt5.QtCore import QAbstractListModel, QModelIndex, QPoint, QRect, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPalette, QPainter
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QTextBrowser,
    QVBoxLayout,
)

from code_intelligence.completion_presentation import (
    beside_rect,
    safe_popup_rect,
    signature_markup,
)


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
    """Native single-line text with colored symbols and readable parameters"""
    ROW_HEIGHT = 22  # Minimum only: actual row height follows the current font.

    def sizeHint(self, option, index):
        """Use the same font metric and padding as popup height calculation"""
        return QSize(480, max(self.ROW_HEIGHT, option.fontMetrics.height() + 4))

    def paint(self, painter, option, index):
        """Paint at integer baseline without scaling a bitmap or rich document.
        
        The symbol retains a theme color; parameter text uses the foreground.
        Selected rows use highlighted text for consistent contrast. Names and 
        owners are elided into separate columns. No per-row Jedi work occurs.
        """
        item, detail = index.data(Qt.UserRole)
        selected = bool(option.state & QStyle.State_Selected)
        foreground = option.palette.color(QPalette.HighlightedText if selected else QPalette.Text)
        
        painter.save()
        painter.setClipRect(option.rect)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setFont(option.font)
        painter.fillRect(option.rect, option.palette.brush(QPalette.Highlight if selected else QPalette.Base))
        painter.setPen(foreground)
        
        size = min(16, option.rect.height() - 4)
        badge = QRect(option.rect.left() + 5, option.rect.top() + (option.rect.height() - size) // 2, size, size)
        painter.drawEllipse(badge)
        painter.drawText(badge, Qt.AlignCenter, item.kind[:1].upper())
        rect = option.rect.adjusted(size + 13, 0, -8, 0)
        metrics = QFontMetrics(option.font)
        
        owner = detail.owner.rsplit('.', 1)[0] if detail and '.' in detail.owner else ''
        owner_width = min(rect.width() // 3, metrics.horizontalAdvance(owner)) if owner else 0
        width = max(0, rect.width() - (owner_width + 12 if owner else 0))
        first = detail.signatures[0] if detail and detail.signatures else item.name
        visible = metrics.elidedText(first, Qt.ElideRight, width)
        baseline = rect.top() + (rect.height() - metrics.height()) // 2 + metrics.ascent()
        popup = self.parent().parent() if self.parent() else None
        colors = getattr(popup, 'colors', {})
        style = {'class': 'classes', 'function': 'function_def', 'keyword': 'keyword'}.get(item.kind, 'default')
        symbol = QColor(colors.get(style, foreground.name())) if not selected else foreground
        
        if visible.startswith(item.name):
            painter.setPen(symbol)
            painter.drawText(rect.left(), baseline, item.name)
            painter.setPen(foreground)
            painter.drawText(rect.left() + metrics.horizontalAdvance(item.name), baseline, visible[len(item.name):])
        else:
            painter.setPen(foreground)
            painter.drawText(rect.left(), baseline, item.name)
            
        if owner:
            painter.setPen(foreground)
            painter.setOpacity(0.75)
            painter.drawText(rect, Qt.AlignVCenter | Qt.AlignRight, metrics.elidedText(owner, Qt.ElideLeft, owner_width))
        painter.restore()
            


def configure_window(widget):
    """Keep keyboard focus in the editor even when a popup becomes visible."""
    widget.setAttribute(Qt.WA_ShowWithoutActivating)
    widget.setFocusPolicy(Qt.NoFocus)
    widget.setFrameShape(QFrame.Box)


def show_rect(widget, rect):
    """Apply safe geometry, or hide if no usable non-overlapping space exists."""
    if rect is None:
        widget.hide()
        return False
    widget.setGeometry(rect)
    if not widget.isVisible():
        widget.show()
        widget.raise_()
    return True


def browser_height(browser, width, maximum):
    """Measure wrapped content; cap long documents and let the browser scroll."""
    browser.document().setTextWidth(max(40, width - 26))
    return min(maximum, max(45, int(browser.document().size().height()) + 16))


class CompletionPopup(QFrame):
    """List window owns a separate delayed documentation window.

    ``docs`` remains the QTextBrowser exposed by the previous implementation.
    Existing controller/tests can still inspect its text. Closing the list
    also hides documentation; neither window ever owns keyboard focus.
    """
    selected = pyqtSignal()
    accepted = pyqtSignal()
    visible_rows_changed = pyqtSignal()

    def __init__(self, editor):
        """Create the model/view and independent documentation pane once."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        configure_window(self)
        self.model = CompletionModel(self)
        self.list = QListView(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(CompletionDelegate(self.list))
        self.list.setUniformItemSizes(True)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.list)
        self.docs_window = QFrame(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        configure_window(self.docs_window)
        self.docs = QTextBrowser(self.docs_window)
        self.docs.setFocusPolicy(Qt.NoFocus)
        self.docs.setOpenLinks(False)
        self.docs.setOpenExternalLinks(False)
        self.docs.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        docs_layout = QVBoxLayout(self.docs_window)
        docs_layout.setContentsMargins(3, 3, 3, 3)
        docs_layout.addWidget(self.docs)
        self.colors = {}
        self._line = QRect()
        self._anchor_x = 0
        self._area = QRect()
        self.list.selectionModel().currentChanged.connect(lambda *_: self.selected.emit())
        self.list.clicked.connect(lambda _: self.accepted.emit())
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.visible_rows_changed.emit())

    def hide(self):
        """Hide both surfaces, including when editing invalidates the session."""
        self.docs_window.hide()
        super().hide()

    def show_items(self, items, line, anchor_x=None, preserve=False):
        """Refresh rows while retaining the selected symbol and scroll position.

        ``preserve`` is true only for filtering the SAME result origin, where
        ordinals still refer to the same candidates. Fresh Jedi results must
        clear details because ordinal zero may now identify another symbol.
        """
        current = self.current_item()
        identity = (current.name, current.insertion, current.kind) if current else None
        scroll = self.list.verticalScrollBar().value()
        details = self.model.details.copy() if preserve else {}
        self.list.selectionModel().blockSignals(True)
        try:
            self.model.reset_items(items)
            self.model.details = details
            row = next((i for i, item in enumerate(items)
                        if (item.name, item.insertion, item.kind) == identity), 0)
            self.list.setCurrentIndex(self.model.index(row))
        finally:
            self.list.selectionModel().blockSignals(False)
        shown = self.reposition(line, anchor_x)
        self.list.verticalScrollBar().setValue(scroll)
        self.list.scrollTo(self.list.currentIndex(), QListView.EnsureVisible)
        self.docs_window.hide()
        if not preserve:
            self.docs.clear()
        return shown
    
    def reposition(self, line, anchor_x=None):
        """Move an existing result without resetting its model or selection.
        
        Window shake, dragging, scrolling and resizing change geometry, not
        source meaning. Preserve row, detail cache and scroll position. Return
        False when no safe rectangle fits; never overlap the cursor row.
        """
        self._line = QRect(line)
        self._anchor_x = line.left() if anchor_x is None else anchor_x
        screen = QApplication.screenAt(QPoint(self._anchor_x, line.center().y())) or QApplication.primaryScreen()
        self._area = screen.availableGeometry()
        row_height = max(CompletionDelegate.ROW_HEIGHT, self.list.fontMetrics().height() + 4)
        wanted = QSize(480, min(9, len(self.model.items)) * row_height + 10)
        return show_rect(self, safe_popup_rect(self._area, line, self._anchor_x, wanted))
    
    
    def current_item(self):
        """Return the selected plain record, or None for an empty/invalid index."""
        row = self.list.currentIndex().row()
        return self.model.items[row] if 0 <= row < len(self.model.items) else None

    def move_selection(self, offset):
        """Move selection without wrapping; keyboard focus remains in the editor."""
        if self.model.items:
            row = max(0, min(len(self.model.items) - 1, self.list.currentIndex().row() + offset))
            index = self.model.index(row)
            self.list.setCurrentIndex(index)
            self.list.scrollTo(index)

    def wanted_rows(self):
        """Resolve selected docs plus only visible uncached rows, at most eight."""
        current = self.current_item()
        wanted = []
        if current:
            detail = self.model.details.get(current.ordinal)
            if detail is None or not detail.documented:
                wanted.append(current.ordinal)
        top = self.list.indexAt(QPoint(1, 1)).row()
        bottom = self.list.indexAt(QPoint(1, self.list.viewport().height() - 1)).row()
        top = max(0, top)
        bottom = bottom if bottom >= top else min(len(self.model.items) - 1, top + 12)
        for item in self.model.items[top:bottom + 1]:
            if item.ordinal not in self.model.details and item.ordinal not in wanted:
                wanted.append(item.ordinal)
            if len(wanted) >= 8:
                break
        return tuple(wanted)

    def show_details(self):
        """Show selected cached docs beside the list only when geometry permits."""
        item = self.current_item()
        detail = self.model.details.get(item.ordinal) if item else None
        if not self.isVisible() or not detail or not detail.documented:
            self.docs_window.hide()
            return
        heading = '\n'.join(detail.signatures) or item.name
        markup = signature_markup(heading, self.colors)
        prose = escape(detail.documentation or 'No documentation available.')
        self.docs.setHtml(f'<pre style="white-space:pre-wrap">{markup}</pre>'
                          f'<p>{escape(detail.owner)}</p><hr>'
                          f'<pre style="white-space:pre-wrap">{prose}</pre>')
        width = 420
        wanted = QSize(width, browser_height(self.docs, width, 300))
        rect = beside_rect(self._area, self._line, self.geometry(), wanted)
        if rect is not None:
            # Re-measure at actual width when the side pane had to shrink.
            wanted.setHeight(browser_height(self.docs, rect.width(), 300))
            rect = beside_rect(self._area, self._line, self.geometry(), wanted)
        show_rect(self.docs_window, rect)

    def apply_editor_theme(self, editor):
        """Use current lexer style colors and editor palette, including light themes.

        Scoped style sheets override the application's generic QTextBrowser
        rules, preventing the white parameter window seen in the old version.
        Palette selection colors retain the application's existing theme.
        """
        lexer = getattr(editor, 'py_lexer', None)
        font = QFont(lexer.editor_font() if lexer and hasattr(lexer, 'editor_font') else editor.font())
        # Popup size is independent of source font size, but retains its family.
        if font.pointSizeF() > 0:
            font.setPointSizeF(max(9.0, font.pointSizeF() - 2.0))
        elif font.pixelSize() > 0:
            font.setPixelSize(max(12, font.pixelSize() - 2))
            
        palette = QPalette(editor.palette())
        if lexer:
            palette.setColor(QPalette.Base, lexer.defaultPaper())
            palette.setColor(QPalette.Window, lexer.defaultPaper())
            palette.setColor(QPalette.Text, lexer.defaultColor())
            palette.setColor(QPalette.WindowText, lexer.defaultColor())
        if palette.color(QPalette.Base).lightness() < 128:
           palette.setColor(QPalette.Text, QColor('#eeeeee'))
           palette.setColor(QPalette.WindowText, QColor('#eeeeee'))
           
        self.colors = {'default': palette.color(QPalette.Text).name()}
        for name in ('keyword', 'string', 'numbers', 'operators', 'function_def', 'classes', 'parameters'):
            style = getattr(lexer, name.upper(), None)
            self.colors[name] = lexer.color(style).name() if style is not None else self.colors['default']
        background = palette.color(QPalette.Base).name()
        foreground = palette.color(QPalette.Text).name()
        selection = palette.color(QPalette.Highlight).name()
        selected_text = palette.color(QPalette.HighlightedText).name()
        for widget in (self, self.list, self.docs_window, self.docs):
            widget.setFont(font)
            widget.setPalette(palette)
            widget.setAutoFillBackground(True)
            widget.setStyleSheet(f'background-color:{background}; color:{foreground};'
                                f'selection-background-color:{selection}; selection-color:{selected_text};')
        self.list.doItemsLayout()


class ParameterPopup(QFrame):
    """Small content-sized call hints, using the same theme and placement rules."""
    def __init__(self, editor):
        """Create a persistent non-activating browser owned by the editor."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        configure_window(self)
        self.browser = QTextBrowser(self)
        self.browser.setFocusPolicy(Qt.NoFocus)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.browser)

    def apply_editor_theme(self, completion_popup):
        """Style both frame and viewport, not only the browser's palette."""
        for widget in (self, self.browser):
            widget.setFont(completion_popup.font())
            widget.setPalette(completion_popup.palette())
            widget.setAutoFillBackground(True)
            widget.setStyleSheet(completion_popup.docs.styleSheet())

    def show_signatures(self, signatures, line, completion_popup, anchor_x=None):
        """Display overloads and emphasize the inferred argument without guessing.

        Full signatures retain defaults, annotations, positional-only markers
        and *args/**kwargs. The active argument is bold on a separate line;
        unknown indices are reported explicitly rather than guessed.
        """
        self.apply_editor_theme(completion_popup)
        blocks = []
        for number, signature in enumerate(signatures, 1):
            active = signature.active
            parameter = (signature.parameters[active] if active is not None and
                         0 <= active < len(signature.parameters) else 'No active parameter inferred')
            label = f'<b>Overload {number}/{len(signatures)}</b><br>' if len(signatures) > 1 else ''
            blocks.append(label + '<pre style="white-space:pre-wrap">' +
                          signature_markup(signature.text, completion_popup.colors) +
                          '</pre>Current argument: <b>' + escape(parameter) + '</b>')
        self.browser.setHtml('<hr>'.join(blocks))
        x = line.left() if anchor_x is None else anchor_x
        screen = QApplication.screenAt(QPoint(x, line.center().y())) or QApplication.primaryScreen()
        width = min(560, screen.availableGeometry().width())
        height = browser_height(self.browser, width, 220)
        show_rect(self, safe_popup_rect(screen.availableGeometry(), line, x, QSize(width, height)))