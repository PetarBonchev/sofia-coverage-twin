# Board

Progress of the build and the decisions that wait for the owner. The page is built from these files on every push and published on GitHub Pages.

## Tasks: `tasks/<id>-<slug>.md`

Specs say what the product does; tasks say what to do, in order. Parts run P0 → P7; inside a part, tasks run in parallel once their `needs` are done.

```
---
id: P2-03
title: Routing: from all stations at once, cutoff, ties, times per street
specs: core/logic/routing          # what to read (spec ids, sometimes with rule numbers)
needs: P2-01, P2-02, P1-06         # tasks that must be done first
status: todo                       # todo | building | blocked | done
owner: agent or person
updated: 2026-12-11
---
Done when: ...                     # replaced by a one-line note when done or blocked
```

The board shows a todo task as **next** when all its `needs` are done.

## Questions: `questions/Q<n>-<slug>.md`

```
---
id: Q3
status: open            # open | answered
blocks: P2-03            # task ids
asked: 2026-12-11
answer:
---
The question, in a few lines.

Options:
1. ...
2. ...

Recommendation: 1, because ...
```

To answer: set `status: answered` and write the answer in `answer:`. The next agent that pulls writes the decision into the spec and sets the task back to `todo`.

## Build the page locally

`python tools/board.py` → `board/_site/index.html`.
