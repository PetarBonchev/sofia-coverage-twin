# Rules for agents

- Specs and code are in English.
- The application supports Bulgarian and English. Write all UI text in English through translation keys, never hard-coded. Bulgarian translations are added in a separate pass.
- A spec ID is its path under `specs/`: `coverage/logic` → `specs/coverage/logic.md`.
- When building a spec, read only that spec, its dependencies and the glossary (`specs/glossary.md`).
- Read `specs/product/overview.md` only when you need the bigger picture (what the product is and who uses it).
- Pull before starting a task and before treating a task as still blocked: the owner answers questions on GitHub.
- If something is missing or unclear in a spec, do not guess: add a question in `board/questions/` (format in `board/README.md`), set the task to `blocked`, and move on to other work.
- Keep your task in `board/tasks/` current: `building` when you start, `review` when it is built and tested, with a one-line note. Commit the board change together with the work.
