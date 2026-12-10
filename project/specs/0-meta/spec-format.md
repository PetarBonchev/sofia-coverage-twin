# Spec format

Goal: an agent can build any spec without asking us anything.

## Structure

- Specs are split by **feature × layer**. Layers: `data`, `logic`, `api`, `view`.
- If a feature has nothing in a layer, that spec does not exist.
- Logic shared between features gets its own spec, even if it is not a full layer. Features reference it through dependencies.
- The `api` spec is the contract between backend and view. It is defined once and referenced by both sides.

## IDs and folders

- The ID is the file path relative to `specs/`, without `.md`. Example: `coverage/logic` → `specs/coverage/logic.md`.
- Folders are feature first; the layer is the file name: `specs/<feature>/<layer>.md`.
- Shared specs live in `specs/core/`.
- If a layer needs more than one spec, the layer becomes a folder: `specs/coverage/logic/travel-time.md` → ID `coverage/logic/travel-time`.

## What every spec contains

| Section | Meaning |
|---|---|
| ID | Short unique name, used for references |
| Dependencies | IDs of the specs it uses |
| Input / Output | What it receives and what it produces |
| Rules | List of rules |
| Examples | Concrete input → expected output; these become the tests |
| Out of scope | What it deliberately does not do |
| Open questions | Empty = ready to build |

Copy `template.md` to start a new spec.
