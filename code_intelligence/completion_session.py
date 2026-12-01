# Reuse a result only while edits stay inside its original identifier prefx.
from dataclasses import replace


class PrefixSession:
    """GUI-owned cache of plain suggestions, never Jedi parser object.
    
    ``start`` and ``end`` are UTF-8 byte positions. A Scintilla modification
    outside that interval permanently invalidates this session. Backspacing
    below the original prefix also invalidates it: results for 'pri' cannot
    supply every result for 'p'. A later Jedi response starts a fresh session.
    """
    def __init__(self, snapshot, items):
        """Capture a common replacement prefix and the request's environment."""
        self.items = tuple(items)
        self.context = (snapshot.path, snapshot.root, snapshot.interpreter)
        
        lengths = {item.prefix_length for item in items}
        self.valid = len(lengths) == 1
        count = next(iter(lengths), 0)
        left = snapshot.code.encode('utf-8')[:snapshot.byte_caret].decode('utf-8')
        
        self.original = left[-count:] if count else ''
        self.valid = self.valid and (not self.original or self.original.isidentifier())
        self.start = snapshot.byte_caret - len(self.original.encode('utf-8'))
        self.end = snapshot.byte_caret
        
    
    def observe(self, position, length, inserted):
        """Accept only insertions/deletions inside the tracked prefix interval.
        
        Called for actual SC_MOD_INSERTTEXT/SC_MOD_DELETETEXT notifications,
        not BEFOREINSERT/BEFOREDEKETE or styling notification. Character validity
        is checked after Qt finished updating the caret.
        """
        if not self.valid:
            return
        limit = position if inserted else position + length
        if position < self.start or limit > self.end:
            self.valid = False
            return
        self.end += length if inserted else -length
        if self.end < self.start + len(self.original.encode('utf-8')):
            self.valid = False
            
    
    def filtered(self, editor, context):
        """Return rebased suggestions, or None when this cache is unsafe.
        
        Read only the current line. ``None`` means discard this session; an 
        empty tuple means the session is valid but no cache name matches.
        Insertion must use these new prefix lengths, never the old lengths.
        """
        caret = editor.SendScintilla(editor.SCI_GETCURRENTPOS)
        if not self.valid or context != self.context or caret != self.end:
            return None
        line = editor.SendScintilla(editor.SCI_LINEFROMPOSITION, caret)
        line_start = editor.SendScintilla(editor.SCI_POSITIONFROMLINE, line)
        if self.start < line_start:
            return None
        raw = editor.text(line).encode('utf-8')
        prefix = raw[self.start - line_start:caret - line_start].decode('utf-8')
        if not prefix.startswith(self.original) or (prefix and not prefix.isidentifier()):
            return None
        return tuple(replace(item, prefix_length=len(prefix)) for item in self.items if item.name.casefold().startswith(prefix.casefold()))
    
