from __future__ import annotations
from typing import Any
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QMenu, QTreeWidget, QTreeWidgetItem

from ruff_implementation.diagnostics_model import Diagnostic, DiagnosticSeverity

class ProblemsPanel(QTreeWidget):
    """Provider-neutral, navigable diagnostic list."""
    
    diagnosticActivated = pyqtSignal(object)
    dictionaryRequested = pyqtSignal(object)
    
    def __init__(self, parent: Any=None) -> None:
        """Configure six columns and connect row activation to diagnostic navigation."""
        super().__init__(parent)
        self.setColumnCount(7)
        self.setHeaderLabels(("Severity", "Provider", "File", "Line", "Column", "Code", "Message"))
        self.itemActivated.connect(self._activate)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._dictionary_menu)
        
    def _dictionary_menu(self, point):
        """Offer a vocabulary action only on the clicked spelling diagnostic."""
        item = self.itemAt(point)
        diagnostic = item.data(0, Qt.UserRole) if item is None else None
        if diagnostic is None or diagnostic.provider not in ('spelling', 'identifier-spelling'):
            return
        menu = QMenu(self)
        action = menu.addAction("Add to project dictionary")
        if menu.exec_(self.viewport().mapToGlobal(point)) is action:
            self.dictionaryRequested.emit(diagnostic)
    
        
    def set_diagnostics(self, diagnostics: list[Diagnostic]) -> None:
        """Replace displayed rows with a complete provider-neutral snapshot."""
        self.clear()
        labels = {
            DiagnosticSeverity.ERROR: "Error",
            DiagnosticSeverity.WARNING: "Warning",
            DiagnosticSeverity.INFORMATION: "Info",
        }
        for diagnostic in diagnostics:
            start = diagnostic.source_range.start
            row = QTreeWidgetItem((
                labels[diagnostic.severity], diagnostic.provider,
                diagnostic.path.name if diagnostic.path else diagnostic.uri,
                str(start.line + 1), str(start.column + 1),
                diagnostic.code, diagnostic.message,
            ))
            row.setData(0, Qt.UserRole, diagnostic)
            self.addTopLevelItem(row)
            
    def _activate(self, item: QTreeWidgetItem, _column: int) -> None:
        """Emit the diagnostic stored on the activated row without parsing visible text."""
        diagnostic = item.data(0, Qt.UserRole)
        if diagnostic is not None:
            self.diagnosticActivated.emit(diagnostic)
            