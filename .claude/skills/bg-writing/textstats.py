# -*- coding: utf-8 -*-
"""Shared helpers for the bg-writing scripts: loading, tokenizing, stemming, frequency list."""
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FREQ_FILE = os.path.join(HERE, "bg_freq.txt")  # "word count" per line, most frequent first

TOKEN = re.compile(r"[А-Яа-яЁёЀ-ӿA-Za-z][А-Яа-яЁёЀ-ӿA-Za-z0-9-]*|\d+(?:[.,]\d+)?%?")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[А-ЯA-Z0-9„\"])")

# Function words: never treated as content, never flagged as rare.
STOP = set("""
а ако аз би бе беше бил била били било биха бъде бъдат в във вас ви все всеки всички всичко всяка всяко всяко
вече да дали до докато дори е един една едно едни ето за защо защото и или им има имат ги го години
й как каква какво какъв като кога когато което които която който колко къде ли между ме мен ми много може
могат мой му на над най не него нея нещо ни нито но някои някой някоя някакъв няколко няма нас обаче около от
още пак по под поради пред преди при през с са се си след сега само си сме според също сте със та така
такива такъв тази те тези то това този той тук тя тях че ще щом я
""".split())

SUFFIXES = sorted(set("""ият ите ата ята ото ето ът ят та то те ия ии ски ска ско ове еве и а я о е ъ""".split()),
                  key=len, reverse=True)


URL = re.compile(r"https?://\S+|www\.\S+|\S+@\S+\.\w+|\b[\w-]+\.(?:com|org|net|info|eu|bg|io|gov|edu)\b\S*")
LATIN = re.compile(r"[A-Za-z]")
LIST_MARK = re.compile(r"^\s*(?:[-*+•]|\d+[.)]|[a-zа-я][.)])\s+")
END_PUNCT = re.compile(r"[.!?…:;»“\"')]\s*$")

# Block kinds. Only "prose" is analysed by default; the rest follow other writing rules
# (tables and lists repeat on purpose, headings and labels are fragments).
KINDS = ("prose", "list", "table", "heading", "label", "reference", "code")


def classify(text, kind=None):
    """Kind of a block: the structural kind if known, else prose / label / reference by shape."""
    t = text.strip()
    if kind in ("heading", "list", "table", "code"):
        return kind
    if URL.search(t) and len(URL.sub("", t).split()) < 12:
        return "reference"  # a source line or a bare link
    words = len(t.split())
    if words < 6 or (words < 15 and not END_PUNCT.search(t)):
        return "label"  # title, cover line, caption, short fragment
    if kind is None and LIST_MARK.match(t):
        return "list"
    return "prose"


def _docx_blocks(path):
    import docx
    from docx.text.paragraph import Paragraph
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    d = docx.Document(path)
    out = []
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[-1]
        if tag == "p":
            p = Paragraph(el, d)
            style = (p.style.name if p.style is not None else "").lower()
            ppr = el.pPr
            if style.startswith(("heading", "title", "заглавие")):
                kind = "heading"
            elif "list" in style or (ppr is not None and ppr.numPr is not None):
                kind = "list"
            else:
                kind = None
            out.append((kind, p.text))
        elif tag == "tbl":
            # one entry per real cell (merged cells appear once); nested tables are read inside their cell
            for tc in el.iter("{%s}tc" % W):
                for p_el in tc.iterchildren("{%s}p" % W):
                    out.append(("table", Paragraph(p_el, d).text))
    return out


def _odt_blocks(path):
    import zipfile
    import xml.etree.ElementTree as ET
    ns = {"text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
          "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
          "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0"}
    T, TB = "{%s}" % ns["text"], "{%s}" % ns["table"]
    root = ET.fromstring(zipfile.ZipFile(path).read("content.xml"))
    body = root.find("office:body/office:text", ns)
    out = []

    def text_of(el):
        parts = [el.text or ""]
        for ch in el:
            if ch.tag == T + "s":
                parts.append(" " * int(ch.get(T + "c", "1")))
            elif ch.tag in (T + "tab", T + "line-break"):
                parts.append(" ")
            else:
                parts.append(text_of(ch))
            parts.append(ch.tail or "")
        return "".join(parts)

    def walk(el, ctx=None):
        for ch in el:
            if ch.tag == T + "h":
                out.append(("heading", text_of(ch)))
            elif ch.tag == T + "p":
                out.append((ctx, text_of(ch)))
            elif ch.tag == T + "list":
                walk(ch, "list")
            elif ch.tag == TB + "table":
                walk(ch, "table")
            else:
                walk(ch, ctx)
    walk(body)
    return out


def _md_blocks(text):
    out, buf, code = [], [], False

    def flush():
        if buf:
            out.append((None, " ".join(x.strip() for x in buf)))
            buf.clear()
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("```"):
            flush()
            code = not code
            continue
        if code:
            out.append(("code", s))
        elif not s:
            flush()
        elif s.startswith("#"):
            flush()
            out.append(("heading", s.lstrip("#").strip()))
        elif s.startswith("|"):
            flush()
            out.extend(("table", c.strip()) for c in s.strip("|").split("|") if c.strip(" -:"))
        elif LIST_MARK.match(s):
            flush()
            out.append(("list", LIST_MARK.sub("", s)))
        else:
            buf.append(s)
    flush()
    return out


def blocks(path):
    """All text blocks of a document in order, as (kind, text). Supports .docx, .odt, .md, .txt."""
    low = path.lower()
    if low.endswith(".docx"):
        raw = _docx_blocks(path)
    elif low.endswith(".odt"):
        raw = _odt_blocks(path)
    else:
        raw = _md_blocks(open(path, encoding="utf-8").read())
    return [(classify(t, k), t.strip()) for k, t in raw if t and t.strip()]


def load(path, kinds=("prose",)):
    """Text of the chosen block kinds, one block per line, plus a count of the skipped kinds."""
    from collections import Counter
    bl = blocks(path)
    skipped = Counter(k for k, _ in bl if k not in kinds)
    return "\n".join(t for k, t in bl if k in kinds), skipped


def skipped_note(skipped):
    if not skipped:
        return "All blocks analysed."
    return "Skipped (other writing rules): " + ", ".join(f"{n} {k}" for k, n in skipped.most_common()) + \
        ". Use --include to add kinds."


ABBREV = re.compile(r"(?:^|\s)(?:г|гр|в|ул|бул|т\.е|т\.нар|напр|др|вкл|млн|млрд|хил|стр|чл|ал|проф|доц|д-р|гл|ас|инж|ок|сл)\.$",
                    re.I)


def sentences(paragraph):
    """Split into sentences without breaking after abbreviations like "2024 г." or "т.е."."""
    out = []
    for piece in SENT_SPLIT.split(paragraph):
        if out and ABBREV.search(out[-1]):
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def paragraphs(text):
    return [p.strip() for p in text.split("\n") if p.strip()]


def tokens(text):
    """List of dicts: word, low, latin, para, sent, idx. URLs and e-mails are dropped first."""
    out, idx = [], 0
    for pi, p in enumerate(paragraphs(text), 1):
        for si, s in enumerate(sentences(p), 1):
            for m in TOKEN.finditer(URL.sub(" ", s)):
                w = m.group(0)
                out.append({"word": w, "low": w.lower(), "latin": bool(LATIN.match(w)),
                            "para": pi, "sent": si, "idx": idx, "sentence": s})
                idx += 1
    return out


def stem(w):
    """Crude Bulgarian stem: strip one inflectional suffix, cap the length. Groups двойник/двойникът/двойника."""
    w = w.lower()
    if len(w) <= 3 or not re.match(r"[а-я]", w):
        return w
    for suf in SUFFIXES:
        need = 4 if suf in ("та", "то", "те", "ът", "ят", "ият", "ото", "ето") else 3
        if w.endswith(suf) and len(w) - len(suf) >= need:
            w = w[: -len(suf)]
            break
    return w[:7]


def is_content(t):
    return t["low"] not in STOP and len(t["low"]) > 2 and not t["low"].isdigit()


class Freq:
    """Frequency list with a stem fallback, so inflected forms (линейките) get the rank of the common form."""

    def __init__(self, rank, cut):
        self.rank, self.cut, self.stem_rank = rank, cut, {}
        for w, r in rank.items():
            k = stem(w)
            if r < self.stem_rank.get(k, 10**9):
                self.stem_rank[k] = r

    def lookup(self, word):
        w = word.lower()
        for prefix in ("най-", "по-"):
            if w.startswith(prefix) and len(w) > len(prefix):
                w = w[len(prefix):]
        if "-" in w:  # Open-Meteo, Google-а: judge by the rarest part
            parts = [self.lookup(p) for p in w.split("-") if p]
            if not parts or None in parts:
                return None
            return max(parts)
        r = self.rank.get(w)
        if r is None:
            r = self.stem_rank.get(stem(w))
        return r


def load_freq():
    """Return a Freq object, or None if bg_freq.txt is missing."""
    if not os.path.exists(FREQ_FILE):
        return None
    rank, counts = {}, []
    with open(FREQ_FILE, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 2 or not parts[1].isdigit():
                continue
            w = parts[0].lower()
            if w not in rank:
                rank[w] = len(rank) + 1
                counts.append(int(parts[1]))
    total, cum, cut = sum(counts), 0, {}
    for r, c in enumerate(counts, 1):
        cum += c
        for q in (0.80, 0.90, 0.95, 0.99):
            if q not in cut and cum / total >= q:
                cut[q] = r
    for q in (0.80, 0.90, 0.95, 0.99):
        cut.setdefault(q, len(counts))
    return Freq(rank, cut)


def rarity(word, freq):
    """1.0 for common words, growing for rarer ones; 3.0 for words not in the list."""
    if freq is None or LATIN.match(word):
        return 1.0  # English terms and names: no extra weight
    r = freq.lookup(word)
    if r is None:
        return 3.0
    return 1.0 + max(0.0, math.log10(r / 300))
