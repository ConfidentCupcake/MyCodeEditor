"""Typing texts: everyday Python. Each top-level def or class is one snippet."""
import json


def word_count(text):
    counts = {}
    for word in text.lower().split():
        counts[word] = counts.get(word, 0) + 1
    return counts


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle]


def chunked(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


class Stack:
    def __init__(self):
        self.items = []

    def push(self, item):
        self.items.append(item)

    def pop(self):
        return self.items.pop()


def save_json(path, data):
    text = json.dumps(data, indent=2, sort_keys=True)
    path.write_text(text, encoding="utf-8")