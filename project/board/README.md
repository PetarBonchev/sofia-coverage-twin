# Board

Progress of the build and the decisions that wait for the owner. The page is built from these files on every push and published on GitHub Pages.

## Tasks: `tasks/<spec id with / as -->.md`

```
---
spec: coverage/view
status: building        # todo | building | review | done | blocked
owner: agent or person
updated: 2026-12-11
---
One line on where it stands.
```

## Questions: `questions/Q<n>-<slug>.md`

```
---
id: Q3
status: open            # open | answered
blocks: coverage/view, kpis/logic
asked: 2026-12-11
answer:
---
The question, in a few lines.

Options:
1. ...
2. ...

Recommendation: 1, because ...
```

To answer: set `status: answered` and write the answer in `answer:`. The agent then writes the decision into the spec and unblocks the task.

## Build the page locally

`python tools/board.py` → `board/_site/index.html`.
