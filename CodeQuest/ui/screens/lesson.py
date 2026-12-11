"""Learning mode, step 2: one topic, one card at a time."""
from core.checker import is_correct, solution
from core.question import Card, Kind, Question, Topic
from core.score import Score
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from ui.screens.base import Screen
from ui.theme import repolish
from ui.widgets.answer_input import AnswerInput
from ui.widgets.choice_bar import ChoiceBar
from ui.widgets.code_view import CodeView


class LessonScreen(Screen):
    def __init__(self, game, topic: Topic, record: bool = True):
        super().__init__(game)
        self.topic = topic
        self.record = record
        self.cards = list(topic.cards)
        self.index = -1
        self.score = Score()
        # State of the question on screen
        self.question: Question | None = None
        self.step = 0                      # current blank
        self.solved: dict[int, str] = {}   # blank -> answer shown in the code
        self.mistakes = 0
        self.finished = False

        heading = QLabel(topic.title)
        heading.setObjectName("heading")
        self.counter = QLabel()
        self.counter.setObjectName("dim")
        self.bar = QProgressBar()
        self.bar.setRange(0, len(self.cards))
        self.bar.setTextVisible(False)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        self.code = CodeView()
        self.answer = AnswerInput()
        self.choices = ChoiceBar()
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.MarkdownText)
        self.feedback.setOpenExternalLinks(True)
        self.reveal_button = QPushButton("Show answer")
        self.next_button = QPushButton("Continue")
        self.next_button.setAutoDefault(True)  # Enter clicks it while it has focus
        # Recall questions: reveal the passage, then grade yourself
        self.reveal_button.setAutoDefault(True)
        self.knew_button = QPushButton("I knew it")
        self.knew_button.setAutoDefault(True)
        self.again_button = QPushButton("Not yet")
        self.again_button.setAutoDefault(True)
        
        top = QHBoxLayout()
        top.addWidget(heading, 1)
        top.addWidget(self.counter)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.reveal_button)
        buttons.addWidget(self.next_button)
        buttons.addWidget(self.knew_button)
        buttons.addWidget(self.again_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 30, 60, 30)
        layout.setSpacing(10)
        layout.addLayout(top)
        layout.addWidget(self.bar)
        layout.addWidget(self.text, 1)
        layout.addWidget(self.code)
        layout.addWidget(self.answer)
        layout.addWidget(self.choices)
        layout.addWidget(self.feedback)
        layout.addLayout(buttons)

        self.answer.submitted.connect(self._submit)
        self.choices.chosen.connect(self._submit)
        self.reveal_button.clicked.connect(self._reveal)
        self.knew_button.clicked.connect(lambda: self._grade(knew=True))
        self.again_button.clicked.connect(lambda: self._grade(knew=False))
        self.next_button.clicked.connect(self._next)
        self._next()

    # --- moving through the cards ------------------------------------------
    def _next(self) -> None:
        self.index += 1
        if self.index > len(self.cards):   # the summary was on screen
            self.back()
            return
        if self.index == len(self.cards):
            self._show_summary()
            return
        card = self.cards[self.index]
        self.bar.setValue(self.index)
        self.counter.setText(f"{self.index + 1} / {len(self.cards)}")
        self._say("", "")
        for button in (self.reveal_button, self.knew_button, self.again_button):
            button.hide()
        if card.question is None:
            self._show_card(card)
        else:
            self._show_question(card.question)

    def _show_card(self, card: Card) -> None:
        self.question = None
        self.answer.hide()
        self.choices.hide()
        if card.kind == "example":
            self.text.setMarkdown("**Example.** Read it line by line, then continue.")
            self.code.show_code(card.text)
            self.code.show()
        else:
            self.text.setMarkdown(card.text)
            self.code.hide()
        self.next_button.setEnabled(True)
        self.next_button.setFocus()

    def _show_question(self, question: Question) -> None:
        self.question, self.step, self.solved = question, 0, {}
        self.mistakes, self.finished = 0, False
        self.text.setMarkdown(question.prompt or "What does this print?")
        self.next_button.setEnabled(False)
        if question.code:
            self._refresh_code()
            self.code.show()
        else:
            self.code.hide()
        if question.kind is Kind.CHOICE:
            self.answer.hide()
            self.choices.set_choices(question.choices)
            self.choices.show()
            self.choices.setFocus()
        else:
            self.choices.hide()
            self.answer.reset()
            self.answer.show()
            self.answer.setFocus()

    def _refresh_code(self) -> None:
        question = self.question
        if question.kind in (Kind.BLANK, Kind.LINE):
            text, spans = question.template.display(self.solved)
            self.code.show_code(text, spans, None if self.finished else self.step)
        else:
            self.code.show_code(question.code)

    # --- answering ---------------------------------------------------------
    def _submit(self, given: str) -> None:
        if self.question is None or self.finished or not given.strip():
            return
        if is_correct(self.question, given, self.step):
            self._accept(given)
            return
        self.mistakes += 1
        self._say(f"✗ Not quite. Try again, or press **Show answer**. ({self.mistakes} wrong)", "wrong")
        self.reveal_button.show()
        if self.question.kind is Kind.CHOICE:
            self.choices.mark(given, "wrong")
        else:
            self.answer.retry()

    def _accept(self, given: str) -> None:
        question = self.question
        if question.kind is Kind.CHOICE:
            self.choices.mark(given, "right")
        if question.kind in (Kind.BLANK, Kind.LINE):
            self.solved[self.step] = given.strip()
            self.step += 1
            if self.step < question.steps:
                self._refresh_code()
                self.answer.reset()
                self._say(f"✓ Blank {self.step} of {question.steps}. Next one.", "right")
                return
        self._complete(revealed=False)

    def _reveal(self) -> None:
        question = self.question
        for index in range(self.step, question.steps):
            self.solved[index] = solution(question, index)
        if question.kind is Kind.CHOICE:
            self.choices.mark(solution(question), "right")
        self._complete(revealed=True)

    def _complete(self, revealed: bool) -> None:
        question = self.question
        self.finished = True
        earned = self.score.add(question, self.mistakes, revealed)
        self.game.progress.record(question.id, correct=not revealed and self.mistakes == 0)
        self.game.progress.save()
        if question.code:
            self._refresh_code()
        self.answer.lock()
        self.choices.lock()
        self.reveal_button.hide()
        if not revealed:
            head = f"✓ **Correct!** +{earned} XP"
        elif question.kind in (Kind.BLANK, Kind.LINE):
            head = "**Solution** is filled in above."
        else:
            head = f"**Answer:** `{solution(question)}`"
        parts = [head]
        if question.explanation:
            parts.append(question.explanation)
        parts += [f"[{url}]({url})" for url in question.docs]
        self._say("\n\n".join(parts), "wrong" if revealed else "right")
        self.next_button.setEnabled(True)
        self.next_button.setFocus()

    def _show_summary(self) -> None:
        score, progress = self.score, self.game.progress
        progress.complete_lesson(self.topic.id, score.points)
        saved = progress.save()
        self.question = None
        self.bar.setValue(len(self.cards))
        self.counter.setText("done")
        for widget in (self.code, self.answer, self.choices, self.reveal_button):
            widget.hide()
        text = (f"## Lesson complete\n\n**+{score.points} XP**\n\n"
                f"- {score.first_try} of {score.total} questions right on the first try\n"
                f"- {score.solved} right after a mistake\n"
                f"- {score.revealed} revealed")
        if not saved:
            text += "\n\n**Your progress could not be saved.**"
        self.text.setMarkdown(text)
        self._say("", "")
        self.next_button.setText("Back to topics")
        self.next_button.setEnabled(True)
        self.next_button.setFocus()

    def _say(self, text: str, state: str) -> None:
        self.feedback.setText(text)
        self.feedback.setProperty("state", state)
        repolish(self.feedback)