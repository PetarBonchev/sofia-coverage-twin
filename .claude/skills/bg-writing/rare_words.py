# -*- coding: utf-8 -*-
"""Bring focus to words a one-pass reader may stumble on, and to sentences that are hard to read.

Usage:  python -X utf8 rare_words.py <file.docx|.odt|.md|.txt> [--include list,table]

Only running prose is analysed by default: tables, lists, headings, cover lines, captions and source lines follow
other writing rules and are skipped (the output says how many). Uses bg_freq.txt (Bulgarian word frequencies).
A band like "99%" means the word is among the words that make up 99% of everyday running text; inflected forms
get the rank of their common form.

Output:
1. Rare words: beyond the 99% band or missing from the list, with count, first place (P<prose paragraph>.S<sentence>)
   and a "name?" tag (capitalised mid-sentence, or an acronym).
2. English words and names, listed apart: they are terms or names, not Bulgarian vocabulary.
3. Uncommon words (95-99% band), compact, to skim. The user's own objections in D2 (филиал, прагове, лимити,
   задръстват, покритието, базовите) sat in or near this band.
4. Rare-word density of the prose, names and English excluded. Approved texts (D2, upr HW1-3, coursework): 19-26
   per 1000 words; the rejected D2 draft's prose was 27, so this is a sanity range, not a quality score.
5. First use already definite: a rare word whose first appearance carries the definite article
   ("Неявното знание", "Диспечерите"), so the text assumes the reader already knows it. This is the one-pass-reader
   gap the user spots as AI-written; it slipped through in the submitted UZ essay.
6. Hard sentences: over 35 words, or 2+ rare words. In approved prose that is 1-9% of sentences.

None of this says a word is wrong or needs a definition. Judge each flagged word: see SKILL.md.
"""
import argparse
import re
import sys
from collections import OrderedDict

from textstats import STOP, load, load_freq, skipped_note, stem, tokens

sys.stdout.reconfigure(encoding="utf-8")
# Definite endings. Left out: short masculine -а/-я (ambiguous) and -ят (verbs share it: разпределят, проверят).
DEFINITE = re.compile(r"(ът|ият|ата|ята|ите|ото|ето|та|то|те)$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--include", default="", help="also analyse these block kinds, e.g. list,table (default: prose only)")
    ap.add_argument("--long", type=int, default=35, help="sentence length in words that counts as long")
    a = ap.parse_args()

    freq = load_freq()
    if freq is None:
        sys.exit("bg_freq.txt is missing next to this script (one 'word count' per line, most frequent first).")
    c95, c99 = freq.cut[0.95], freq.cut[0.99]
    text, skipped = load(a.file, ("prose",) + tuple(k.strip() for k in a.include.split(",") if k.strip()))
    toks = tokens(text)

    def rank(t):
        w = t["low"]
        if w in STOP or re.search(r"\d", w) or t["latin"]:
            return 0  # English words are listed separately
        r = freq.lookup(w)
        return 10**9 if r is None else r

    def is_name(t):
        """Capitalised mid-sentence, or an acronym: a name, not vocabulary."""
        return (t["word"].isupper() and len(t["word"]) > 1) or \
            (t["word"][0].isupper() and not t["sentence"].lstrip("„\"(").startswith(t["word"]))

    # first use of each stem: a definite article there presents the word as already known to the reader
    first_of = {}
    for t in toks:
        first_of.setdefault(stem(t["low"]), t)

    def assumed_known(t):
        w = t["low"]
        return first_of.get(stem(w)) is t and bool(DEFINITE.search(w)) and not w.startswith(("най-", "по-"))

    rare, uncommon, latin = OrderedDict(), OrderedDict(), OrderedDict()
    known_first = []
    for t in toks:
        if t["latin"]:
            latin[t["word"]] = latin.get(t["word"], 0) + 1
            continue
        r = rank(t)
        if r > c99 and not is_name(t) and assumed_known(t):
            known_first.append(t)
        if r > c99:
            e = rare.setdefault(t["low"], {"count": 0, "first": t, "word": t["word"]})
            e["count"] += 1
        elif r > c95:
            uncommon[t["low"]] = uncommon.get(t["low"], 0) + 1

    n = max(1, len(toks))
    n_rare = sum(e["count"] for e in rare.values() if not is_name(e["first"]))
    print(f"{n} words of prose. {skipped_note(skipped)}")
    print(f"Rare-word density (names and English excluded): {1000 * n_rare / n:.0f} per 1000 words "
          f"(approved texts 19-26).\n")

    print(f"Rare words ({len(rare)}), in order of first use (P = prose paragraph):")
    for w, e in rare.items():
        t = e["first"]
        print(f"  {e['word']:<22} x{e['count']:<3} first P{t['para']}.S{t['sent']}{'   name?' if is_name(t) else ''}")
    if latin:
        print(f"\nEnglish words / names ({len(latin)}): " +
              ", ".join(f"{w}{' x%d' % c if c > 1 else ''}" for w, c in latin.items()))

    print(f"\nUncommon words ({len(uncommon)}), skim for jargon or a plainer word:")
    items = [f"{w}{' x%d' % c if c > 1 else ''}" for w, c in uncommon.items()]
    line = "  "
    for it in items:
        if len(line) + len(it) > 110:
            print(line.rstrip(", "))
            line = "  "
        line += it + ", "
    print(line.rstrip(", "))

    print(f"\nFirst use already definite ({len(known_first)}): the text treats these as known. Check each is"
          f" introduced before (other wording) or explained here; common knowledge is fine:")
    for t in known_first:
        print(f"  {t['word']:<22} P{t['para']}.S{t['sent']}: {t['sentence'][:90]}{'...' if len(t['sentence']) > 90 else ''}")
    if not known_first:
        print("  none")

    sents = OrderedDict()
    for t in toks:
        d = sents.setdefault((t["para"], t["sent"]), {"n": 0, "rare": [], "text": t["sentence"]})
        d["n"] += 1
        if rank(t) > c99 and not is_name(t):
            d["rare"].append(t["word"])
    hard = [(k, d) for k, d in sents.items() if d["n"] > a.long or len(d["rare"]) >= 2]
    print(f"\nHard sentences (> {a.long} words or 2+ rare words):")
    for (p, s), d in hard:
        print(f"  P{p}.S{s}: {d['n']} words, rare: {', '.join(d['rare']) or '-'}")
        print(f"     {d['text'][:110]}{'...' if len(d['text']) > 110 else ''}")
    if not hard:
        print("  none")
    lens = [d["n"] for d in sents.values()]
    print(f"\nSentences: {len(lens)}, average {sum(lens) / max(1, len(lens)):.1f} words, longest {max(lens, default=0)}.")


if __name__ == "__main__":
    main()
