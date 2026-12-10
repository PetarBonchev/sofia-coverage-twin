# -*- coding: utf-8 -*-
"""Mechanical lint for Bulgarian prose. Hints only: a hit is something to look at, not an error.

Usage:  python -X utf8 check.py <file.md|file.txt|file.docx>
"""
import re
import sys
from collections import Counter

RULES = [
    ("long dash", r"[—–]", "use a normal hyphen '-'"),
    ("bold", r"\*\*[^*]+\*\*", "no bold in body text"),
    ("не X, а Y", r"\bне\b[^.!?]{1,80},\s*а\b", "contrast pattern - state what is, unless the contrast is the point"),
    ("не само ... но", r"\bне само\b[^.!?]*\bно\b", "staged 'not only ... but' pattern"),
    ("starts with Да/Не", r"(?m)^\s*(Да|Не),", "don't open a paragraph with Да,/Не,"),
    ("paragraph opens with a back-reference", r"(?m)^\s*(Това|Тази|Този|Тези|Той|Тя|Те|Така)\b",
     "a paragraph can't open with 'this/it' - name the thing"),
    ("calque 'also known as'", r"\b(още известн\w+ като|също известн\w+ като)\b", "say 'наричаме ги ...' or define first"),
    ("sentence opens with Също,", r"(?:^|[.!?]\s+)Също,", "English 'Also,' calque"),
    ("anglicism лимит", r"\bлимит\w*", "use 'гранична стойност' / 'праг' if the reader knows it"),
    ("filler intensifier", r"\b(изключително|наистина|ключов\w*|безспорно|несъмнено)\b", "often padding"),
    ("hedge", r"\bможе би най-", "hedged superlative - keep only if meant"),
    ("triple list", r"\b\w+, \w+ и \w+ (са|е)\b", "rule-of-three list - check it's not decorative"),
]
STOP = {"около", "които", "която", "което", "между", "когато", "защото", "много", "повече", "България"[:6].lower()}
WORD = re.compile(r"[А-Яа-яЁёЀ-ӿ]{5,}")  # Cyrillic words of 5+ letters


def load(path):
    """Prose only: tables, lists, headings and labels follow other rules (see textstats.blocks)."""
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
    from textstats import load as ts_load, skipped_note
    text, skipped = ts_load(path)
    print(skipped_note(skipped))
    return text


def main(path):
    text = load(path)
    paras = [p for p in text.split("\n") if p.strip() and not p.startswith("#")]
    hits = 0
    for name, rx, hint in RULES:
        for m in re.finditer(rx, text):
            line = text.count("\n", 0, m.start()) + 1
            print(f"L{line} [{name}] {m.group(0)[:70]!r} -> {hint}")
            hits += 1
    for i, p in enumerate(paras, 1):
        for s in __import__("textstats").sentences(p):
            rep = [w for w, c in Counter(w.lower()[:6] for w in WORD.findall(s) if w.lower() not in STOP and w.lower()[:6] not in STOP).items() if c > 1]
            if rep:
                print(f"P{i} [repeat in sentence] stems {rep}: {s[:70]!r}")
                hits += 1
    opens = Counter(p.split()[0].lower() for p in paras if p.split())
    for w, c in opens.items():
        if c > 1:
            print(f"[repeated paragraph opening] '{w}' x{c}")
            hits += 1
    print(f"{hits} hint(s). Hints, not errors - ignore false positives.")


if __name__ == "__main__":
    main(sys.argv[1])
