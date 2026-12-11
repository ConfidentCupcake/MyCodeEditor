# Points for one run (a lesson now; Arcade adds combos in M4). 
from core.question import Question


class Score:
    def __init__(self):
        self.points = 0
        self.first_try = 0      # questions solved without a mistake
        self.solved = 0         # solved after one or more mistakes
        self.revealed = 0       # the player pressed "Show answer"
        
    def add(self, question: Question, mistakes: int, revealed: bool) -> int:
        """Book one finished question and return the points it earned."""
        if revealed:
            self.revealed += 1
            return 0
        if mistakes == 0:
            self.first_try += 1
            earned = 10 * question.difficulty
        else:
            self.solved += 1
            earned = 5 * question.difficulty
        self.points += earned
        return earned
    
    @property
    def total(self) -> int:
        return self.first_try + self.solved + self.revealed
    
    
    