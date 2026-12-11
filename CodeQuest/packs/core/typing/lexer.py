"""Typing texts: lexers and parsers."""
import re

TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>\w+)|(?P<OP>[-+*/()])|(?P<SKIP>\s+)")


def tokenize(source):
    tokens = []
    for match in TOKEN_RE.finditer(source):
        kind = match.lastgroup
        if kind != "SKIP":
            tokens.append((kind, match.group()))
    return tokens


def is_identifier_start(char):
    return char.isalpha() or char == "_"


class Scanner:
    def __init__(self, text):
        self.text = text
        self.pos = 0

    def peek(self):
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def advance(self):
        char = self.peek()
        self.pos += 1
        return char


def parse_sum(tokens):
    value = int(tokens.pop(0))
    while tokens and tokens[0] in "+-":
        op = tokens.pop(0)
        right = int(tokens.pop(0))
        value = value + right if op == "+" else value - right
    return value