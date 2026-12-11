"""Turn one guide topic into a draft lesson: cards, questions and typing texts."""
import hashlib
import re
from dataclasses import dataclass, field

from core.typing_texts import chunks
from importers.autoblank import autoblank
from importers.diffquiz import diff_template, is_complete_python
from importers.guide_content import code_blocks, paragraphs, questions_in, quizzes
from importers.guide_formats import GuideTopic, Section

SKIP_SECTION = re.compile(r"contents|reference|inventory|exercise|solution|knowledge check|checklist|"
                          r"checkpoint|progress|verification|expected|debug|how to use|^implementation step|"
                          r"^step \d", re.IGNORECASE)
KNOWLEDGE_CHECK = re.compile(r"knowledge check", re.IGNORECASE)
OLD_LABEL = re.compile(r"\b(old|before|existing|find exactly)\b", re.IGNORECASE)
NEW_LABEL = re.compile(r"\b(new|after|replace with|replacement|result|replace only)\b", re.IGNORECASE)
COMPLETE_LABEL = re.compile(r"complete|create this file|new file|full", re.IGNORECASE)
BACKTICKED = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]*)(?:\(\))?`")
WORD = re.compile(r"[a-z][a-z0-9_]{3,}")
STOP = {"this", "that", "with", "from", "what", "which", "when", "where", "does", "must", "should",
        "rather", "than", "into", "your", "have", "there", "their", "they", "only", "after", "before"}
LIMITS = {"explain": 12, "example": 3, "typed": 10, "recall": 6, "diff": 4, "blank": 3}
MAX_SNIPPETS = 6
EXPLAIN_CHARS = 1500


@dataclass
class DraftCard:
    kind: str                 # explain | example | typed | recall | blank | diff
    line: int                 # where it came from in the guide; cards are sorted by it
    text: str = ""            # explain: Markdown; example: code; questions: the prompt
    code: str = ""            # blank and diff: the template with {?...?}
    old: str = ""             # diff: the code before the change, shown on its own card first
    answers: tuple[str, ...] = ()
    explanation: str = ""
    difficulty: int = 1
    ignore_case: bool = False
    fragment: bool = False

    @property
    def local_id(self) -> str:
        """Stable while the question's content stays the same."""
        digest = hashlib.sha1(f"{self.text}\n{self.code}".encode()).hexdigest()[:8]
        return f"{self.kind}-{digest}"


@dataclass
class DraftTopic:
    id: str
    title: str
    source: str
    cards: list[DraftCard] = field(default_factory=list)
    snippets: list[str] = field(default_factory=list)


def extract_topic(topic: GuideTopic) -> DraftTopic:
    draft = DraftTopic(f"guides.{topic.key[:60].strip('-')}", topic.title, f"{topic.source}:{topic.line}")
    cards: list[DraftCard] = []
    passages = [(line, text) for section in topic.sections if not SKIP_SECTION.search(section.title)
                for line, text in paragraphs(section)]
    targets = {name.rsplit(".", 1)[-1] for _line, text in passages for name in BACKTICKED.findall(text)}
    for section in topic.sections:
        cards += _explain(section)
        for quiz in quizzes(section):
            answers = tuple(answer for answer in quiz.accepted if answer and "|" not in answer)
            if answers:                         # "|" separates answers in the pack format
                cards.append(DraftCard("typed", quiz.line, quiz.label, answers=answers,
                                       explanation=quiz.explanation, ignore_case=True))
        if KNOWLEDGE_CHECK.search(section.title):
            for line, question in questions_in(section):
                passage = best_passage(question, passages)
                if passage:
                    cards.append(DraftCard("recall", line, question, explanation=passage))
        cards += _from_code(section, targets)
    for block in (b for s in topic.sections for b in code_blocks(s) if b.lang == "python"):
        try:
            texts = chunks(block.code)
        except SyntaxError:
            continue
        for text in texts:
            if 3 <= text.count("\n") + 1 <= 25 and text not in draft.snippets:
                draft.snippets.append(text)
    del draft.snippets[MAX_SNIPPETS:]
    draft.cards = _limit(sorted(cards, key=lambda card: card.line))
    return draft


def _explain(section: Section) -> list[DraftCard]:
    """One reading card: the section's first paragraphs, up to about EXPLAIN_CHARS characters."""
    if section.level == 0 or SKIP_SECTION.search(section.title):
        return []
    parts, size = [], 0
    for _line, text in paragraphs(section):
        if size + len(text) > EXPLAIN_CHARS and parts:
            break
        parts.append(text)
        size += len(text)
    body = "\n\n".join(parts)
    if len(body.split()) < 25:
        return []
    return [DraftCard("explain", section.line, f"### {section.title}\n\n{body}")]


def _from_code(section: Section, targets: set[str]) -> list[DraftCard]:
    """Diff questions from OLD/NEW pairs, example cards, and auto-blanks from complete code."""
    cards = []
    blocks = [block for block in code_blocks(section) if block.lang == "python"]
    pairs = []                                  # [OLD block, the last NEW block after it]
    for block in blocks:
        if OLD_LABEL.search(block.label) and not NEW_LABEL.search(block.label):
            pairs.append([block, None])
        elif NEW_LABEL.search(block.label) and pairs:
            pairs[-1][1] = block
    used = set()
    for old_block, new_block in pairs:
        template = diff_template(old_block.code, new_block.code) if new_block else None
        if template:
            used.add(id(new_block))
            cards.append(DraftCard("diff", new_block.line, "The card before shows the code before this "
                                   "step. Fill in what the step changed.", code=template,
                                   old=old_block.code.strip("\n"), difficulty=2,
                                   fragment=not is_complete_python(template_solution(template))))
    for block in blocks:
        lines = block.code.strip("\n").count("\n") + 1
        if id(block) in used or not 3 <= lines <= 40:
            continue
        if "example" in block.label.lower() or "example" in section.title.lower():
            cards.append(DraftCard("example", block.line, block.code.strip("\n")))
        elif COMPLETE_LABEL.search(block.label) and 6 <= lines <= 30:
            template = autoblank(block.code, targets)
            if template:
                cards.append(DraftCard("blank", block.line, f"Complete the code from *{section.title}*.",
                                       code=template, difficulty=2))
    return cards


def template_solution(template: str) -> str:
    """The code with every blank replaced by its first answer."""
    return re.sub(r"\{\?(.+?)\?\}", lambda m: m.group(1).split("|")[0], template)


def best_passage(question: str, passages: list[tuple[int, str]]) -> str | None:
    """The paragraph that shares the most words with the question (at least two), or None."""
    wanted = {word for word in WORD.findall(question.lower().replace("`", "")) if word not in STOP}
    best, best_score = None, 1
    for _line, text in passages:
        if text.startswith("|"):
            continue                            # a table reads badly as an answer
        score = len(wanted & set(WORD.findall(text.lower().replace("`", ""))))
        if score > best_score:
            best, best_score = text, score
    return best[:800] if best else None


def _limit(cards: list[DraftCard]) -> list[DraftCard]:
    """At most LIMITS[kind] cards of each kind, and no question twice."""
    counts: dict[str, int] = {}
    kept, seen = [], set()
    for card in cards:
        if counts.get(card.kind, 0) >= LIMITS[card.kind] or card.local_id in seen:
            continue
        counts[card.kind] = counts.get(card.kind, 0) + 1
        seen.add(card.local_id)
        kept.append(card)
    return kept