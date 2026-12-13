"""Build the board page from board/tasks and board/questions.

Usage: python tools/board.py [out_dir]   (default: board/_site)
"""
import html
import shutil
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "board"
STATUSES = ["blocked", "building", "next", "todo", "done"]
PARTS = {"P0": "Skeleton", "P1": "Data", "P2": "Travel time and routing", "P3": "Results",
         "P4": "API", "P5": "Client shell", "P6": "Views and actions", "P7": "Operations", "P8": "Speed and usability",
         "P9": "Ambulance availability and settings", "P10": "Map controls and layout"}


def read(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text.strip()
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.split("#", 1)[0].strip()
    return meta, m.group(2).strip()


def esc(s):
    return html.escape(s or "")


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else BOARD / "_site"
    tasks = [read(p) for p in sorted((BOARD / "tasks").glob("*.md"),
              key=lambda path: (int(path.stem.split("-")[0][1:]), path.stem))]
    questions = [read(p) + (p.name,) for p in sorted((BOARD / "questions").glob("*.md"),
                                         key=lambda p: int(re.sub(r"\D", "", p.stem.split("-")[0]) or 0))]
    edit = "https://github.com/PetarBonchev/sofia-coverage-twin/edit/main/project/board/questions/"
    questions = [({**m, "_edit": edit + f}, b) for m, b, f in questions]
    open_q = [q for q in questions if q[0].get("status") != "answered"]
    feedback = [read(p) for p in sorted((BOARD / "feedback").glob("*.md"),
                                        key=lambda p: int(re.sub(r"\D", "", p.stem.split("-")[0]) or 0))] \
        if (BOARD / "feedback").exists() else []

    def shots_of(m):
        # paths are relative to board/shots/; tolerate a copied "board/shots/" prefix
        return [x.strip().removeprefix("board/shots/").removeprefix("shots/")
                for x in m.get("shots", "").split(",") if x.strip()]

    # latest screens: done tasks with shots, newest first
    shown = sorted([(m, b) for m, b in tasks if shots_of(m)], key=lambda t: (t[0].get("updated", ""), int(t[0]["id"].split("-")[0][1:]), t[0]["id"]), reverse=True)
    gallery = "".join(
        f'<a class="shot" href="shots/{esc(sh)}"><img src="shots/{esc(sh)}" loading="lazy" alt="">'
        f'<span><span class="mono">{esc(m.get("id"))}</span> {esc(m.get("title"))}</span></a>'
        for m, _ in shown[:8] for sh in shots_of(m)[:1])

    fb_rows = "".join(
        f'<div class="t"><div><span class="mono">{esc(m.get("id"))}</span> '
        f'<span class="sub">on {esc(m.get("task"))} · {esc(m.get("status"))} · {esc(m.get("asked"))}</span></div>'
        f'<div class="note">{esc(b)}</div>'
        + (f'<div class="note sub">{esc(m.get("note"))}</div>' if m.get("note") else "") + "</div>"
        for m, b in feedback)
    done_q = [q for q in questions if q[0].get("status") == "answered"]

    total = len(tasks)
    status = {m.get("id"): m.get("status", "todo") for m, _ in tasks}
    done = sum(1 for v in status.values() if v == "done")

    def col_of(m):
        st = m.get("status", "todo")
        if st != "todo":
            return st
        needs = [n.strip() for n in m.get("needs", "").split(",") if n.strip()]
        return "next" if all(status.get(n) == "done" for n in needs) else "todo"

    # progress per part
    feats = {}
    for m, _ in tasks:
        f = m.get("id", "P?").split("-", 1)[0]
        feats.setdefault(f, [0, 0])
        feats[f][1] += 1
        if m.get("status") == "done":
            feats[f][0] += 1

    def qblock(m, body):
        return (f'<div class="q"><div class="qh"><span class="mono">{esc(m.get("id"))}</span>'
                f'<span class="sub">{"blocks " + esc(m.get("blocks")) if m.get("blocks") else "non-blocking"} · asked {esc(m.get("asked"))}</span></div>'
                f'<pre>{esc(body)}</pre>'
                + (f'<div class="ans"><span class="cap">Answer</span> {esc(m.get("answer"))}</div>' if m.get("answer")
                   else f'<a class="edit" href="{esc(m["_edit"])}">Answer on GitHub</a>')
                + "</div>")

    def screenshots(m):
        shots = shots_of(m)
        if not shots:
            return ""

        def thumbnail(sh):
            name = Path(sh).stem.replace("-", " ")
            return (f'<a href="shots/{esc(sh)}"><img class="thumb" src="shots/{esc(sh)}" '
                    f'loading="lazy" alt="{esc(m.get("id"))} {esc(name)}"></a>')

        first = thumbnail(shots[0])
        if len(shots) == 1:
            return first
        return (first + f'<details class="screens"><summary>More screens ({len(shots)-1})</summary>'
                + "".join(thumbnail(sh) for sh in shots[1:]) + "</details>")

    cols = []
    for s in STATUSES:
        items = [(m, b) for m, b in tasks if col_of(m) == s]
        rows = "".join(
            f'<div class="t"><div><span class="mono">{esc(m.get("id"))}</span> {esc(m.get("title"))}</div>'
            f'<div class="sub">{esc(m.get("owner") or "unassigned")} · {esc(m.get("updated"))}</div>'
            + (f'<div class="note">{esc(b)}</div>' if b and s in ("building", "blocked", "done") else "")
            + screenshots(m)
            + "</div>"
            for m, b in items)
        cols.append(f'<details class="col {s}" open><summary class="ch"><span class="cap">{s}</span>'
                    f'<span class="num sub">{len(items)}</span></summary><div class="list">{rows}</div></details>')

    feat_rows = "".join(
        f'<div class="fr"><span><span class="mono">{esc(f)}</span> {esc(PARTS.get(f, ""))}</span><span class="bar"><i style="width:{100 * d / n:.0f}%"></i></span>'
        f'<span class="num">{d}/{n}</span></div>' for f, (d, n) in feats.items())

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Board</title><style>
:root{{color-scheme:dark;--bg:#1B1916;--surface:#24211D;--border:#3A352F;--muted:#A39B8F;--text:#EDE8E0;--accent:#8C95D9;--warn:#D9A24A;--err:#E07A6E;--ok:#6FBF8E}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:Inter,"Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--text);font-size:13px;padding:28px 32px}}
.mono{{font-family:"JetBrains Mono",Consolas,monospace;font-size:12px}}
.num{{font-variant-numeric:tabular-nums}} .sub{{color:var(--muted)}}
.cap{{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}
header{{display:flex;align-items:center;gap:14px;padding-bottom:18px;border-bottom:1px solid var(--border);margin-bottom:22px}}
header h1{{font-size:18px;font-weight:600}} header .r{{margin-left:auto;text-align:right}}
.big{{font-size:28px;font-weight:600}}
h2{{margin:0 0 10px}}
.qs{{margin-bottom:26px}}
.q{{background:var(--surface);border:1px solid var(--border);border-radius:4px;margin-bottom:10px}}
.qh{{display:flex;gap:14px;padding:10px 14px;border-bottom:1px solid var(--border)}}
.q pre{{white-space:pre-wrap;font-family:inherit;padding:12px 14px;line-height:1.5;overflow-wrap:anywhere}}
.edit{{display:inline-block;margin:0 14px 12px;color:var(--accent,#a5b4fc)}}
.ans{{padding:10px 14px;border-top:1px solid var(--border)}}
.grid{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-bottom:26px}}
.ch{{display:flex;justify-content:space-between;padding:0 2px 8px;list-style:none;cursor:pointer}} .ch::-webkit-details-marker{{display:none}}
.col.blocked .cap{{color:var(--err)}} .col.building .cap{{color:var(--accent)}} .col.next .cap{{color:var(--ok)}}
.list{{background:var(--surface);border:1px solid var(--border);border-radius:4px}}
.t{{padding:9px 12px;border-bottom:1px solid var(--border)}} .t:last-child{{border-bottom:0}}
.note,.ans{{margin-top:4px;overflow-wrap:anywhere}}
.feats{{max-width:520px}}
.fr{{display:grid;grid-template-columns:230px 1fr 48px;gap:12px;align-items:center;padding:5px 0}}
.bar{{height:6px;background:var(--border);position:relative}} .bar i{{position:absolute;inset:0 auto 0 0;background:var(--accent)}}
.fr .num{{text-align:right}}
.empty{{color:var(--muted);padding:6px 0 18px}}
.t .mono{{overflow-wrap:anywhere}}
.gal{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}}
.shot{{display:block;background:var(--surface);border:1px solid var(--border);border-radius:4px;color:var(--text);text-decoration:none}}
.shot img{{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;border-bottom:1px solid var(--border)}}
.shot > span{{display:block;padding:8px 10px}}
.screens summary{{margin-top:8px;color:var(--accent);cursor:pointer}}
.thumb{{display:block;width:100%;margin-top:8px;border:1px solid var(--border);border-radius:3px}}
.list:empty{{display:none}}
.ch .num::after{{content:' ▾';color:var(--muted)}} details:not([open]) .ch .num::after{{content:' ▸'}}
@media (max-width:760px){{
  body{{padding:16px 14px;font-size:14px}}
  header{{flex-wrap:wrap;gap:10px}}
  header h1{{font-size:16px}} .big{{font-size:22px}}
  .grid{{grid-template-columns:1fr;gap:6px}}
  .col{{border-bottom:1px solid var(--border);padding:8px 0}}
  .col .ch{{padding:6px 2px}}
  .col .list{{margin-top:6px}}
  .t{{padding:11px 12px}}
  .qh{{flex-direction:column;gap:2px}}
  .fr{{grid-template-columns:150px 1fr 44px}}
}}
</style></head><body>
<header>
<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#8C95D9" stroke-width="1.2"><circle cx="12" cy="12" r="10.5"/><circle cx="12" cy="12" r="6.5"/><circle cx="12" cy="12" r="2.2" fill="#8C95D9"/></svg>
<div><h1>Sofia Coverage · board</h1><div class="sub">built {date.today().isoformat()}</div></div>
<div class="r"><div class="big num">{done}/{total}</div><div class="sub">tasks done</div></div>
</header>
<div class="qs"><h2 class="cap">Waiting for you · {len(open_q)}</h2>
{"".join(qblock(m, b) for m, b in open_q) or '<div class="empty">Nothing waiting.</div>'}</div>
{('<div class="qs"><h2 class="cap">Latest screens</h2><div class="gal">' + gallery + '</div></div>') if gallery else ""}
{('<div class="qs"><h2 class="cap">Your feedback</h2><div class="list">' + fb_rows + '</div></div>') if fb_rows else ""}
<div class="grid">{"".join(cols)}</div>
<div class="feats"><h2 class="cap">By part</h2>{feat_rows}</div>
{('<div class="qs" style="margin-top:26px"><h2 class="cap">Answered</h2>' + "".join(qblock(m, b) for m, b in done_q) + "</div>") if done_q else ""}
<script>
if (matchMedia('(max-width:760px)').matches)
  document.querySelectorAll('details.col.todo, details.col.done').forEach(d => d.removeAttribute('open'));
</script>
</body></html>"""
    out.mkdir(parents=True, exist_ok=True)
    if (BOARD / "shots").exists():
        shutil.copytree(BOARD / "shots", out / "shots", dirs_exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(out / "index.html")


if __name__ == "__main__":
    main()
