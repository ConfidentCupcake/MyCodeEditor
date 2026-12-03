# Bounded asynchronous Jedi analysis: plain inputs in, plain results out.
from jedi import Project, Script
from PyQt5.QtCore import QThread, pyqtSignal

from code_intelligence.completion_data import CallSignature, Details, Suggestion
from code_intelligence.jedi_guard import serialized_jedi


class CompletionWorker(QThread):
    """Run one Jedi at a time with a latest-request mailbox per job type.
    
    Public methods are called on the GUI thread. Only run/_evaluate execute on 
    the worker thread. _busy remains true until Qt delivers finished, avoiding
    a restart race when isRunning() becomes false before that queued signal.
    Jedi objects are created, used and released inside the existing global
    guard; no parser-backed object is retained between jobs or sent to widgets.
    """
    completed = pyqtSignal(object, object)
    signatures = pyqtSignal(object, object)
    detailed = pyqtSignal(object, object)
    failed = pyqtSignal(object, str)
    
    def __init__(self):
        """Create a stopped worker; the editor owns its shutdown lifetime."""
        super().__init__(None)
        self.file_path = None # Existing MainWindow Sace As compatibility.
        self._pending = {}
        self._job = None
        self._busy = False
        self._epoch = 0
        self._closing = False
        self.finished.connect(self._finished)
        
    
    def submit(self, kind, snapshot, ordinals=(), selected=-1):
        """Queue analysis or at most eight rows; replace older queued work.
        
        Analysis has priority over detail. An executing Jedi call cannot be 
        forcibly interrupted; invalidation prevents its result being applied.
        """
        if self._closing:
            return
        self._pending[kind] = (self._epoch, kind, snapshot, tuple(ordinals)[:8], selected)
        self._launch()
        
        
    def invalidate(self):
        """Cancel queued jobs and make executing work obsolete without waiting."""
        self._epoch += 1
        self._pending.clear()
        
        
    def _launch(self):
        """Move the highes-priority pending job into the worker's immutable input."""
        if self._busy or self._closing or not self._pending:
            return
        kind = 'analysis' if 'analysis' in self._pending else 'details'
        self._job = self._pending.pop(kind)
        self._busy = True
        self.start()
        
    
    def _finished(self):
        """Release the GUI-side busy flag after run has really finished."""
        self._busy = False
        self._launch()
        
        
    def _obsolete(self, epoch):
        """Cheap cooperative check between Jedi operations, never a hard cancel."""
        return self._closing or epoch != self._epoch
    
    
    def run(self):
        """Evaluate one job; report error with its snapshot for stale filtering."""
        job = self._job
        try:
            self._evaluate(job)
        except Exception as error:
            if not self._obsolete(job[0]):
                self.failed.emit(job[2], f'{type(error).__name__}: {error}')
                
    
    @serialized_jedi
    def _evaluate(self, job):
        """Keep every Jedi operation inside the project's shared parser lock.
        
        Recreate the cheap Script facade for detail jobs. Keeping old completion
        objects would be undsafe when another editor reuses Jedi's fast parser.
        Only the selected row receives a docstring; visible rows get signatures.
        """
        epoch, kind, snapshot, ordinals, selected = job
        if self._obsolete(epoch):
            return
        project = (Project(snapshot.root, environment_path=snapshot.interpreter) if snapshot.root else None)
        script = Script(code=snapshot.code, path=snapshot.path, project=project)
        if kind == 'analysis':
            entries = []
            if snapshot.offer_completions:
                for ordinal, item in enumerate(script.complete(snapshot.line, snapshot.column)):
                    if self._obsolete(epoch):
                        return
                    entries.append(Suggestion(ordinal, item.name, item.name_with_symbols, item.type, item.get_completion_prefix_length()))
            if self._obsolete(epoch):
                return
            self.completed.emit(snapshot, tuple(entries))
            if entries:
                # The controller hides all hints while a completion list is show,
                # Do not spend parser time computing invisible hints
                if not self._obsolete(epoch):
                    self.signatures.emit(snapshot, ())
                return
            if self._obsolete(epoch):
                return
            calls = tuple(CallSignature(s.to_string(), s.name, tuple(p.to_string() for p in s.params), s.index) for s in script.get_signatures(snapshot.line, snapshot.column))
            if not self._obsolete(epoch):
                self.signatures.emit(snapshot, calls)
        else:
            candidates = script.complete(snapshot.line, snapshot.column)
            for ordinal in ordinals:
                if self._obsolete(epoch):
                    return
                if not 0 <= ordinal < len(candidates):
                    continue
                item = candidates[ordinal]
                signatures = tuple(s.to_string() for s in item.get_signatures())
                owner = item.full_name or item.module_name or ''
                documented = ordinal == selected
                doc = item.docstring(raw=True, fast=True) if documented else ''
                if not self._obsolete(epoch):
                    self.detailed.emit(snapshot, Details(ordinal, signatures, owner, doc, documented))
                    
        
    
    def shutdown(self):
        """Stop queueing/results; existing editor shutdown waits asynchronously."""
        self._closing = True
        self.invalidate()
        self.requestInterruption()