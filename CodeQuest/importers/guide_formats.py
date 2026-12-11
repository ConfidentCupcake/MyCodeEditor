"""Split a Markdown guide into sections and topics. No Qt.

A '#' line inside a code fence is code, not a heading, and a fence closes only with
the same character, at least as long, and without an info string after it.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
TOPIC_HEADING = re.compile(r"^Topic\s+\d+\s*[:.]", re.IGNORECASE)
CHAPTER_HEADING = re.compile(r"^CHAPTER\s+\d+\b", re.IGNORECASE)
# "MyCodeEditor — Topic 08: Snippets" or "CHAPTER 37: Incremental ..." -> the part after the prefix
TITLE_PREFIX = re.compile(r"^(?:MyCodeEditor\s*[—:-]\s*)?(?:(?:Topic|CHAPTER)\s+\d+\s*[:.—-]\s*)?",
                          re.IGNORECASE)


@dataclass
class Section:
    level: int                # 1..6; 0 for the text before the first heading
    title: str
    line: int                 # line number of the heading; 0 for that first text
    body: list[str] = field(default_factory=list)

    def numbered(self):
        """(line number, text) for every body line."""
        return enumerate(self.body, self.line + 1)


@dataclass
class GuideTopic:
    title: str
    key: str                  # the normalized title: the same topic in two guides has the same key
    source: str               # file name of the guide
    line: int
    sections: list[Section]


def closes(match: re.Match, fence: str) -> bool:
    """Does this fence line close a block that was opened with fence?"""
    marker = match.group(1)
    return marker[0] == fence[0] and len(marker) >= len(fence) and not match.group(2).strip()


def split_sections(text: str) -> list[Section]:
    sections, fence = [], None
    current = Section(0, "", 0)
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                fence = None
        elif match:
            fence = match.group(1)
        elif heading := HEADING.match(line):
            sections.append(current)
            current = Section(len(heading.group(1)), heading.group(2), number)
            continue
        current.body.append(line)
    sections.append(current)
    return sections


def title_key(title: str) -> str:
    """'CHAPTER 37: Incremental syntax highlighting — preserve colors' -> 'incremental-syntax-highlighting'"""
    text = TITLE_PREFIX.sub("", title.strip())
    head = re.split(r"\s+[—–-]\s+", text, maxsplit=1)[0]
    if len(head.split()) >= 2:          # "MarkdownEditor — complete guide" keeps its details
        text = head
    return "-".join(re.findall(r"[a-z0-9]+", text.lower()))


def split_topics(text: str, source: str) -> list[GuideTopic]:
    """One topic per '## Topic NN:', else one per '# CHAPTER NN', else the whole file."""
    sections = split_sections(text)
    starts = [i for i, s in enumerate(sections) if s.level == 2 and TOPIC_HEADING.match(s.title)]
    if len(starts) < 2:
        starts = [i for i, s in enumerate(sections) if s.level == 1 and CHAPTER_HEADING.match(s.title)]
    if len(starts) < 2:
        first = next((s for s in sections if s.level == 1), None)
        title = first.title if first else Path(source).stem.replace("_", " ")
        return [GuideTopic(title, title_key(title), source, first.line if first else 1, sections)]
    topics = []
    for number, start in enumerate(starts):
        end = starts[number + 1] if number + 1 < len(starts) else len(sections)
        head = sections[start]
        topics.append(GuideTopic(head.title, title_key(head.title), source, head.line, sections[start:end]))
    return topics