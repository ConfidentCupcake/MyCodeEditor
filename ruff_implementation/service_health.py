# Observe existing analysis services without starting a second analysis pipeline. 
from importlib.metadata import PackageNotFoundError, version
import sys

from PyQt5.QtCore import QObject, QTimer
from PyQt5.QtWidgets import (
    QDialog, 
    QHBoxLayout, 
    QLabel, 
    QPushButton, 
    QTreeWidget, 
    QTreeWidgetItem,
    QVBoxLayout,
)


def connection_state(ready, started, retrying, error):
    """Describe transport readiness; a PID alone never proves LSP readiness.
    
    Args are cheap booleans plus retained error text. Retry takes precedence
    over the old error because the transport has schedule another attempt.
    This function does not inspect diagnostics or declare source code correct.
    """
    if ready:
        return 'Ready'
    if retrying:
        return 'Retry schedule'
    if started:
        return 'Starting'
    return 'Failed' if error else 'Stopped'


class ServiceHealth(QObject):
    """Own a persistent status button and a reusable, nonmodal details dialog.
    
    The MainWindow owns this QObject and the widgets. Every 500 ms we sample
    existing metadata only: no source text, subprocess probe, parser or wait.
    Fetch current clients on every refresh because restart replaces objects.
    """
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.closed = False
        try:
            self.spelling_version = version('pyspellchecker')
        except PackageNotFoundError:
            self.spelling_version = 'Not installed in editor runtime'
        self.button = QPushButton('Analysis services', window)
        self.button.setToolTip('Show analysis services, environments and errors')
        window.statusBar().addPermanentWidget(self.button)
        
        self.dialog = QDialog(window)
        self.dialog.setWindowTitle('Analysis services')
        self.dialog.resize(1000, 350)
        layout = QVBoxLayout(self.dialog)
        layout.addWidget(QLabel(
            'Ready means the server handshake completed, not that your code is error-free.\nLast error is retained history. Spelling uses the editor runtime.', self.dialog))
        self.tree = QTreeWidget(self.dialog)
        self.tree.setColumnCount(5)
        self.tree.setHeaderLabels(('Service', 'State', 'Version', 'Interpreter', 'Last error'))
        layout.addWidget(self.tree)
        self.rows = {name: QTreeWidgetItem(self.tree, [name]) for name in ('Ruff', 'Basedpyright', 'Spelling')}
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.actions = []
        for label, callback in (
            ('Restart Ruff + Basedpyright', self.restart_servers),
            ('Retry spelling', self.retry_spelling),
            ('Choose interpreter', window.choose_interpreter),
            ('Refresh', self.refresh),
            ):
            action = QPushButton(label, self.dialog)
            action.clicked.connect(callback)
            controls.addWidget(action)
            self.actions.append(action)
        self.button.clicked.connect(self.show)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()
        
    def _server_row(self, client):
        """Read current transport metadata; version comes from initialize reply."""
        state = connection_state(client.is_ready, client._started, client._restart_timer.isActive(), client.last_error)
        return [state, client.server_version, str(client.python_executable), client.last_error]
        
    def refresh(self):
        """Update existing rows in place, preserving selection and column widths.
        
        'Waiting for results' means Ruff has outstanding edited-buffer work,
        not proof of CPU usage. The other server exposes transport readiness.
        Spelling is Ready only after a complete worker scan; before that it is
        Idle / not validated. Invalid syntax is not a service crash.
        """
        if self.closed:
            return
        w = self.window
        ruff = self._server_row(w.ruff_lsp_client)
        if ruff[0] == 'Ready' and any(getattr(getattr(d.analysis_owner, 'ruff_lsp', None), 'pending_diagnostics', False) for d in w.documents.all()):
            ruff[0] = 'Waiting for results'
        types = self._server_row(w.providers.client)
        spell = w.spelling
        if spell.health_error:
            state = 'Failed'
        elif spell.is_running():
            state = 'Analysing'
        elif spell.last_scan_complete:
            state = 'Ready'
        else:
            state = 'Idle / not validated'
        rows = {'Ruff': ruff, 'Basedpyright': types, 'Spelling': [state, self.spelling_version, sys.executable, spell.last_error]}
        for name, values in rows.items():
            item = self.rows[name]
            for column, value in enumerate(values, 1):
                if item.text(column) != value:
                    item.setText(column, value)
                    item.setToolTip(column, value)
        summary = ' | '.join(f'{name}: {values[0]}' for name, values in rows.items())
        self.button.setText('Analysis: attention' if any(values[0] in ('Failed', 'Stopped') for values in rows.values()) else 'Analysis services')
        self.button.setToolTip(summary)
        
    
    def show(self):
        """Reuse the dialog instead of creating a new signal/timer set per click."""
        if not self.closed:
            self.refresh()
            self.dialog.show()
            self.dialog.raise_()
            self.dialog.activateWindow()
            
    def restart_servers(self):
        """Use MainWindow's existing restart path, including document reconnection.
        
        Ruff restart also restarts Basedpyright in this repository. The UI says so 
        explicitly. Never call start() on a client already shutting down.
        """
        if self.closed:
            self.window._restart_ruff()
            self.refresh()
        
    def retry_spelling(self):
        """Invalidate vocabulary/results: existing scheduling starts eligible work."""
        if not self.closed:
            self.window.spelling.reload()
            self.refresh()
    
    def shutdown(self):
        """Stop observing before provider teardown; no additional process to await."""
        self.closed = True
        self.timer.stop()
        self.dialog.hide()
        self.button.setEnabled(False)
        for action in self.actions:
            action.setEnabled(False)
    
    
    
    
    
    