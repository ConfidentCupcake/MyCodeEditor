# Extend the existing editor-oriented tab API with movable document pages
from uuid import uuid4
from PyQt5.QtCore import Qt, QEvent, QMimeData, QPoint
from PyQt5.QtGui import QDrag, QCursor
from PyQt5.QtWidgets import QApplication, QTabWidget, QTabBar, QMainWindow, QAction
from .multi_tab_view import MultiTabView

MIME = 'application/x-mycodeeditor-tab'


class TabBar(QTabBar):
    """Use native reorder inside the bar, MIME moves after leaving its bounds."""
    def __init__(self, group):
        super().__init__(group)
        self.group = group
        self.origin = QPoint()
        self.pressed_editor = None
        self.setAcceptDrops(True)
    
    
    def mousePressEvent(self, event):
        self.origin = event.pos()
        index = self.tabAt(event.pos())
        self.pressed_editor = self.group.widget(index) if event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)
        
    
    def mouseMoveEvent(self, event):
        if (self.pressed_editor is not None and event.buttons() & Qt.LeftButton and (event.pos() - self.origin).manhattanLength() >= QApplication.startDragDistance() and not self.rect().contains(event.pos())):
            editor, self.pressed_editor = self.pressed_editor, None
            self.group.manager.start_drag(editor, self)
            return
        super().mouseMoveEvent(event)

    
    def mouseReleaseEvent(self, event):
        self.pressed_editor = None
        super().mouseReleaseEvent(event)
    
    
    def valid(self, event):
        manager = self.group.manager
        return (manager.drag_editor is not None and event.mimeData().hasFormat(MIME) and bytes(event.mimeData().data(MIME)) == manager.drag_token)
    
    
    def dragEnterEvent(self, event):
        if self.valid(event):
            event.setDropAction(Qt.MoveAction)
            event.accept()
            
    
    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)
        
    
    def dropEvent(self, event):
        if not self.valid(event):
            event.ignore()
            return
        index = self.tabAt(event.pos())
        self.group.manager.drop_editor(self.group.manager.drag_editor, self.group, index)
        event.setDropAction(Qt.MoveAction)
        event.accept()
    
    
class EditorGroup(QTabWidget):
    """Expose editors to existing callers while Qt internally owns full pages.
    
    widget/currentWidget/indexOf intentionally preserve MultiTabView's old 
    editor contract. page() explicitly retrieves the underlying Qt page.
    """
    def __init__(self, manager):
        super().__init__(manager)
        self.manager = manager
        self.host = None
        self.setTabBar(TabBar(self))
        
    def page(self, index):
        return super().widget(index)
    
    def widget(self, index):
        page = self.page(index)
        return page.editor if page else None
    
    def currentWidget(self):
        return self.widget(self.currentIndex())
    
    def indexOf(self, editor):
        return super().indexOf(self.manager.pages.get(editor)) if editor in self.manager.pages else - 1
    
    def addTab(self, editor, *args):
        page = self.manager.pages.get(editor)
        if page is None:
            page = self.manager.page_factory(editor)
            self.manager.pages[editor] = page
        return super().addTab(page, *args)
    
    
class DetachedWindow(QMainWindow):
    """A tab-group host, not another MainWindow or another analysis service."""
    def __init__(self, manager, group):
        super().__init__(manager.window(), Qt.Window)
        self.manager, self.group = manager, group
        self.closing_tabs = False
        self.setWindowTitle('CodeEditor - Detached tabs')
        self.setWindowIcon(manager.window().windowIcon())
        self.setCentralWidget(group)
        self.resize(1000,700)
        # Associate the same actions; do not duplicate handlers or shortcuts
        self.addActions(manager.window().findChildren(QAction))
        
        
    def closeEvent(self, event):
        """Use the existing close path; a retained tab vetoes window closure
        
        Already closed earlier tabs stay closed if a later prompt is cancelled,
        matching the existing sequential close-all behavior. Pinned tabs also
        veto closure until explicitly unpinned; no data is silently discarded.
        """
        self.closing_tabs = True
        try:
            while self.group.count():
                editor = self.group.widget(0)
                self.manager.closeEditorRequested.emit(editor)
                if self.group.count() and self.group.widget(0) is editor:
                    return
                # Save As can replace the editor. Retr=y the replacement via 
                # the same close path on the next loop iteration.
            event.accept()
        finally:
            self.closing_tabs = False
        self.manager._remove_empty_group(self.group)
                
    
class DetachableTabView(MultiTabView):
    """Keep the existing editor registry and add window/page ownership.
    
    page_factory(editor) returns one DocumentPage. Groups include attached
    and detached groups so Save All, close, search and session traversal keep
    seeing all editor views. At least one attached group always remains
    """
    def __init__(self, parent=None, page_factory=None):
        self.pages = {}
        self.page_factory = page_factory
        self.drag_editor = None
        self.drag_token = b''
        self.drag_cancelled = False
        self.dragging = False
        super().__init__(parent)
        QApplication.instance().focusChanged.connect(self._focus_changes)
        
    def _create_group(self, after=None):
        group = EditorGroup(self)
        group.setTabsClosable(True)
        group.setMovable(True)
        group.setDocumentMode(True)
        group.setElideMode(Qt.ElideMiddle)
        group.currentChanged.connect(lambda index, target=group: self._on_group_current_changed(target, index))
        group.tabCloseRequested.connect(lambda index, target=group: self._on_group_close_requested(target, index))
        group.setContextMenuPolicy(Qt.CustomContextMenu)
        group.customContextMenuRequested.connect(lambda pos, target=group: self.tabContextMenuRequested.emit(target, pos))
        group.tabBar().installEventFilter(self)
        position = self._groups.index(after) + 1 if after in self._groups else len(self._groups)
        self._groups.insert(position, group)
        self.insertWidget(len(self.attached_groups()) - 1, group)
        self._set_active_group(group)
        self._resize_group()
        return group
    
    def attached_groups(self):
        return [group for group in self._groups if group.host is None]
    
    def _resize_group(self):
        count = len(self.attached_groups())
        if count:
            self.setSizes([max(self.width() // count, 1)] * count)
            
            
    def _focus_changes(self, old, current):
        if current:
            for editor, page in self.pages.items():
                if current is page or page.isAncestorOf(current):
                    group = self.group_for_editor(editor)
                    if group:
                        self._set_active_group(group)
                    break
    
    
    def focus_editor(self, editor):
        group = self.group_for_editor(editor)
        if not group:
            return False
        group.setCurrentIndex(group.indexOf(editor))
        self._set_active_group(group)
        host = group.window()
        host.show()
        host.raise_()
        host.activateWindow()
        self.pages[editor].focus_content()
        return True
    
    def add_editor(self, editor, title, group=None):
        result = super().add_editor(editor, title, group)
        self.pages[editor].focus_content()
        return result
    
    def move_editor(self, editor, destination):
        result = super().move_editor(editor, destination)
        if result:
            self.focus_editor(editor)
        return result
    
    def detach_editor(self, editor, position=None):
        if self.group_for_editor(editor) is None:
            return None
        group = self._create_group()
        host = DetachedWindow(self, group)
        group.host = host
        if position is not None:
            host.move(position)
        host.show()
        self.move_editor(editor, group)
        self._resize_groups()
        return host
    
    def attach_editor(self, editor):
        return self.move_editor(editor, self.attached_groups()[0])
    
    def drop_editor(self, editor, destination, index=-1):
        if self.move_editor(editor, destination) and index >= 0:
            destination.tabBar().moveTab(destination.indexOf(editor), min(index, destination.count() - 1))

    def _remove_empty_group(self, group):
        if group not in self._groups or group.count() or self.dragging:
            return
        if group.host and group.host.closing_tabs:
            return
        if group.host is None and len(self.attached_groups()) == 1:
            return
        self._groups.remove(group)
        host = group.host
        if host:
            host.hide()
            host.deleteLater()
        else:
            group.setParent(None)
            group.deleteLater()
        self._set_active_group(self.attached_groups()[0])
        self._resize_groups()
           
    def remove_editor(self, editor):
        if editor not in self.pages:
            return False
        result = super().remove_editor(editor)
        if result:
            self.pages.pop(editor).release()
        return result
    
    def mode_for(self, editor):
        page = self.pages.get(editor)
        return page.mode if page else 'source'
    
    def set_mode(self, editor, mode):
        if editor in self.pages:
            self.pages[editor].set_mode(mode, focus=False)
            
    def eventFilter(self, watched, event):
        if self.dragging and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self.drag_cancelled = True
        return super().eventFilter(watched, event)
    
    def start_drag(self, editor, bar):
        """Keep the source alive until QDrag's nested event loop has ended."""
        self.drag_editor = editor
        self.drag_token = uuid4().hex.encode('ascii')
        self.drag_cancelled = False
        self.dragging = True
        app = QApplication.instance()
        app.installEventFilter(self)
        drag = QDrag(bar)
        mime = QMimeData()
        mime.setData(MIME, self.drag_token)
        drag.setMimeData(mime)
        try:
            action = drag.exec_(Qt.MoveAction)
            point = QCursor.pos()
            over_bar = any(group.tabBar().rect().contains(group.tabBar().mapFromGlobal(point)) for group in self._groups if group.isVisible())
            if action == Qt.IgnoreAction and not self.drag_cancelled and not over_bar:
                self.detach_editor(editor, point)
        finally:
            app.removeEventFilter(self)
            self.dragging = False
            self.drag_editor = None
            self.drag_token = b''
            drag.deleteLater()
            for group in list(self._groups):
                self._remove_empty_group(group)
            
