# -*- coding: utf-8 -*-
"""Find words and phrases that repeat too often or too close together.

Usage:  python -X utf8 repeats.py <file.docx|.odt|.md|.txt> [--top 15] [--window N] [--ignore екип,база]

Only items with at least one pair closer than the window are shown. The window defaults to the text's average
sentence length, so "close" means roughly the same or the next sentence: what a one-pass reader notices.
(Calibrated on the approved D2: one sentence ~20 words gives ~20 items; two sentences gave 40+, mostly topic words.)

Words are grouped by a crude stem (двойник / двойникът / двойника). Phrases are 2-3 consecutive content
words inside one sentence. Each item gets a score: every pair of neighbouring occurrences adds
exp(-gap / window), where gap is the distance in words, so close repeats weigh much more than spread-out
ones. Rarer words weigh more (needs bg_freq.txt; without it all words weigh the same). Longer phrases weigh more.

Output per item: score, count, the closest gap in words, the share of the text its occurrences span
(small span = concentrated in one place), and where each occurrence is (P<paragraph>.S<sentence>).
A hit is a hint: a key term of the topic may repeat on purpose. Look at the close and concentrated ones.
"""
import argparse
import math
import sys
from collections import defaultdict

from textstats import is_content, load, load_freq, rarity, skipped_note, stem, tokens

sys.stdout.reconfigure(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--window", type=float, default=None,
                    help="words; default = average sentence length of the text")
    ap.add_argument("--include", default="", help="also analyse these block kinds, e.g. list,table (default: prose only)")
    ap.add_argument("--ignore", default="", help="comma-separated topic words to skip, e.g. екип,база")
    a = ap.parse_args()

    text, skipped = load(a.file, ("prose",) + tuple(k.strip() for k in a.include.split(",") if k.strip()))
    toks = tokens(text)
    n_words = max(1, len(toks))
    n_sents = len({(t["para"], t["sent"]) for t in toks}) or 1
    if a.window is None:
        a.window = round(n_words / n_sents)
    rank = load_freq()
    ignore = {stem(w.strip()) for w in a.ignore.split(",") if w.strip()}
    content = [t for t in toks if is_content(t) and stem(t["low"]) not in ignore]

    items = defaultdict(list)  # key -> list of (token index, surface)
    for t in content:
        items[(stem(t["low"]),)].append((t["idx"], t["word"]))
    for n in (2, 3):
        for i in range(len(content) - n + 1):
            seq = content[i:i + n]
            if len({(t["para"], t["sent"]) for t in seq}) > 1:
                continue
            if seq[-1]["idx"] - seq[0]["idx"] > n + 2:  # allow a couple of function words in between
                continue
            key = tuple(stem(t["low"]) for t in seq)
            surface = " ".join(t["word"] for t in seq)
            items[key].append((seq[0]["idx"], surface))

    by_idx = {t["idx"]: t for t in toks}
    results = []
    for key, occ in items.items():
        if len(occ) < 2:
            continue
        pos = sorted(p for p, _ in occ)
        gaps = [b - a_ for a_, b in zip(pos, pos[1:])]
        if min(gaps) > a.window:
            continue
        close = sum(math.exp(-g / a.window) for g in gaps)
        words = [s.split()[0] for _, s in occ]
        weight = sum(rarity(w, rank) for w in words) / len(words)
        score = close * weight * (1.6 ** (len(key) - 1))
        span = (pos[-1] - pos[0]) / n_words
        forms = defaultdict(int)
        for _, s in occ:
            forms[s.lower()] += 1
        label = max(forms, key=forms.get)
        locs = [f"P{by_idx[p]['para']}.S{by_idx[p]['sent']}" for p in pos]
        results.append((score, key, label, len(occ), min(gaps), span, locs, sorted(forms)))

    # drop single words fully covered by a listed phrase with the same count
    results.sort(key=lambda r: -r[0])
    phrase_keys = {(k, c) for _, k, _, c, *_ in results if len(k) > 1}
    shown, out = 0, []
    for r in results:
        score, key, label, count, gap, span, locs, forms = r
        if len(key) == 1 and any(key[0] in pk and c == count for pk, c in phrase_keys):
            continue
        out.append(r)
        shown += 1
        if shown >= a.top:
            break

    print(f"{n_words} words, {len(content)} content words. {len(out)} close repeats "
          f"(window {a.window:g} words = average sentence{'' if rank else ', no bg_freq.txt: rarity not weighted'}).\n{skipped_note(skipped)}\n")
    for score, key, label, count, gap, span, locs, forms in out:
        where = "concentrated" if span < 0.25 else "spread"
        extra = f"  forms: {', '.join(forms)}" if len(forms) > 1 else ""
        print(f"{score:5.2f}  x{count}  closest {gap:>3} words  span {span:4.0%} ({where})  '{label}'")
        print(f"       at {' '.join(locs)}{extra}")


if __name__ == "__main__":
    main()
