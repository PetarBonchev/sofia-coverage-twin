# Rules for agents

- Specs and code are in English.
- Never commit secrets (API keys). They live in `.env`, which git ignores; keep `.env.example` current with the names only.
- The application supports Bulgarian and English. Write all UI text in English through translation keys, never hard-coded. Bulgarian translations are added in a separate pass.
- A spec ID is its path under `specs/`: `coverage/logic` → `specs/coverage/logic.md`.
- Read `specs/product/overview.md` only when you need the bigger picture (what the product is and who uses it).

## Workflow

Work is split into tasks in `board/tasks/` (format in `board/README.md`). Commit straight to `main`; no pull requests.

1. `git pull`. First, for every question in `board/questions/` with `status: answered` whose `blocks` task is still `blocked`: write the decision into the spec, set the task back to `todo`, and commit and push both together. Then take the first `open` item in `board/feedback/` if there is one; otherwise the first `todo` task (lowest id) whose `needs` are all `done`.
2. Claim it: set `status: building`, `owner`, `updated`; commit and push only that. If the push is rejected, pull and start again at step 1.
3. Read the task's specs, their dependencies and the glossary (`specs/glossary.md`). Nothing else is required reading.
4. Write tests from the specs' rules and examples, then the code, until the task's "Done when" holds.
5. **Numbers are not questions.** A parameter value the spec leaves `open` or to research and tuning: take it from `research/parameters.md`, or else choose a reasonable starting value yourself. Write it into the spec marked "starting value", with a one-line reason, and go on; validation and tuning adjust it later.
6. If something else is missing or unclear in a spec (behaviour, not a number), do not guess: add a question in `board/questions/`, set the task to `blocked` with a one-line note, push, and go back to step 1.
7. When done: pull with rebase, run the tests again, set `status: done` and replace "Done when" with a one-line note on what was built (for feedback: fill `note`). If the screen changed, save screenshots (Playwright, 1280×800) under `board/shots/<task id>/` and list them in `shots:` relative to that folder, e.g. `shots: P5-02/layout.png` (not `board/shots/P5-02/layout.png`). Commit the code, screenshots and the board file together and push.
8. Repeat until no task can be taken.
