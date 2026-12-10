---
name: commit
description: How to write git commit messages in this repo. Use whenever creating a git commit.
---

# Commit messages

Based on Chris Beams, "How to Write a Git Commit Message".

## Subject line
1. Start with a capital letter.
2. Use the imperative mood: "Add spec format", not "Added" or "Adds".
3. Say what the commit does, not why.
4. Keep it under 50 characters; never over 72.
5. No period at the end.

## Body (optional)
6. Separate it from the subject with one blank line.
7. Explain why the change was made, only when it is not obvious.
8. Wrap lines at 72 characters.

## Example

```
Add ID and folder rules to spec format

Agents need to find a dependency's file without a lookup table,
so the spec ID is now the file path.
```
