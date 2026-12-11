"""Check all packs and print a summary. Run from the project root:

    python -m tools.validate_bank
"""
import sys
from collections import Counter

import settings
from core.packs import load_bank


def main() -> int:
    bank = load_bank(settings.PACK_DIRS)
    for error in bank.errors:
        print(f"ERROR {error.path}:{error.line}: {error.message}")
    kinds = Counter(question.kind.value for question in bank.questions.values())
    print(f"{len(bank.tracks)} tracks, {len(bank.topics)} topics, {len(bank.questions)} questions")
    print("by kind: " + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())))
    print(f"typing: {len(bank.snippets)} snippets")
    for track in bank.sorted_tracks():
        for topic in bank.topics_of(track.id):
            print(f"  {track.title:<14} {topic.id:<16} {len(topic.questions):>3} questions")
    return 1 if bank.errors else 0


if __name__ == "__main__":
    sys.exit(main())
    