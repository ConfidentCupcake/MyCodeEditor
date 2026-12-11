"""Import your implementation guides as drafts: python -m tools.import_guides"""
import sys
import time

import settings as cfg

from importers.guide_import import Config, import_guides


def main() -> int:
    started = time.perf_counter()
    report = import_guides(Config.load(cfg.GUIDES_CONFIG), cfg.GUIDE_PACK)
    print(f"{report.guides} guides, {report.topics} topics, {len(report.duplicates)} duplicates skipped")
    cards = ", ".join(f"{kind} {n}" for kind, n in sorted(report.cards.items()))
    print(f"{report.drafts} draft topics: {cards}")
    print(f"{report.snippets} typing snippets")
    for line in report.duplicates:
        print(f"  duplicate {line}")
    for error in report.errors:
        print(f"error: {error}", file=sys.stderr)
    print(f"drafts in {cfg.GUIDE_PACK / 'drafts'}  ({time.perf_counter() - started:.1f} s)")
    print("Review them in Pack Studio.")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())