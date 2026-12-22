"""The platform speaks no template's language (roadmap ON3 step 5).

Business words of a template (the ofícios office today) belong in its `vocabulary.yaml`, never in `backend/app`. The
scan counts them per file; a file may hold at most the count of the allowlist below, the occurrences that predate the
rule. The allowlist may only shrink: a file with fewer occurrences than allowed fails too, so its entry is lowered
(or removed) in the same change.
"""
import functools
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT / "backend" / "app"

#: The words of the ofícios template, case-insensitive, accented or not.
BUSINESS_WORDS = re.compile(r"of[ií]cios?|minutas?|\bcnj\b|controladoria|jur[ií]dic", re.IGNORECASE)

#: Occurrences that predate the rule, per file, all in comments and docstrings. Lower these; never raise them.
ALLOWLIST = {
    "models/workspace.py": 3,
    "services/answer_actions.py": 1,
    "services/alerts.py": 1,
    "flows/registry.py": 1,
    "mcp_adapter/tools/my_work.py": 1,
}


@functools.cache
def _occurrences() -> Counter:
    counts: Counter = Counter()
    for path in PLATFORM.rglob("*.py"):
        found = len(BUSINESS_WORDS.findall(path.read_text(encoding="utf-8")))
        if found:
            counts[path.relative_to(PLATFORM).as_posix()] = found
    return counts


def test_platform_vocabulary_new_business_word_fails():
    over = {path: count for path, count in _occurrences().items() if count > ALLOWLIST.get(path, 0)}
    assert over == {}, f"business words in platform code (move them to the template's vocabulary.yaml): {over}"


def test_platform_vocabulary_allowlist_only_shrinks():
    stale = {path: (allowed, _occurrences().get(path, 0)) for path, allowed in ALLOWLIST.items()
             if _occurrences().get(path, 0) < allowed}
    assert stale == {}, f"lower these allowlist entries to the counts found (allowed, found): {stale}"


def test_platform_vocabulary_pattern_matches_the_template_words():
    assert BUSINESS_WORDS.findall("Ofício, minuta, CNJ, Controladoria, jurídico") == [
        "Ofício", "minuta", "CNJ", "Controladoria", "jurídic"]
