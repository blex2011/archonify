---
name: context-save-archon
description: Save working context (Archon version of context-save). Use when the user says "save progress", "save state", "context save", "save my work", or asks to list saved contexts ("context-save list"). Writes the same checkpoint file that context-restore reads, through the deterministic Archon workflow context-save-archon.
---

# context-save-archon

This skill saves the state of the current work session, or lists saved sessions.
You write the summary. The Archon workflow `context-save-archon` reads git, computes the path, writes the file and checks it.
Do not change any code. The workflow fails the save if the checkout changes during the run.

## Pick the mode

- No argument, or a title (for example `auth refactor`): **Save**. Keep the title the user typed.
- `list`: **List**. If the user also typed `--all`, list all branches.
- `resume` or `restore`: do not run the workflow. Tell the user: "Use `/context-restore` instead — save and restore are separate skills now."

## Save

1. Write a JSON file to a new temp path (for example from `mktemp`). Fill it from this conversation:

   ```json
   {"title": "3 to 6 words",
    "summary": "1 to 3 sentences: the goal and the current progress",
    "decisions": ["each choice made, with its reason"],
    "remaining": ["each next step, in priority order"],
    "notes": ["gotchas, blocked items, open questions, things tried that failed"]}
   ```

   If the user typed a title, use it. If not, infer a short title from the work.
   Ask the user for a title only if you truly cannot infer one.
   Put every decision, next step and blocker from the conversation into the file.
   Use an empty list only when the conversation has none.
   Do not copy the git log into the summary. The workflow reads git itself.

2. Run these commands in one shell, in the repository. The first line registers the folder with Archon once and prints the same id on every later call. Replace `<json>` with the temp path. Add `--input title="<title>"` only when the user typed a title. Add `--input state_root=<folder>` only when the user named a gstack state folder:

   ```bash
   project="$(archon project add --path "$(git rev-parse --show-toplevel)" --json | sed -n 's/.*"id": "\([0-9a-f]*\)".*/\1/p' | head -1)"
   archon workflow run --workflow context-save-archon --project "$project" --no-worktree \
     --input mode=save --input-file summary=<json>
   ```

3. Show the user only the `CONTEXT SAVED` block and the `Restore later` line from the output. Delete the temp file.

If the run fails, show the user only the error lines from the output (for example the `CHECKPOINT INVALID` list or `bad input`).
Do not write the checkpoint file yourself.

## List

Run these commands in one shell, in the repository:

```bash
project="$(archon project add --path "$(git rev-parse --show-toplevel)" --json | sed -n 's/.*"id": "\([0-9a-f]*\)".*/\1/p' | head -1)"
archon workflow run --workflow context-save-archon --project "$project" --no-worktree \
  --input mode=list
```

Add `--input all=true` when the user typed `--all`. Show only the `SAVED CONTEXTS` table, or the `No saved contexts yet` line, from the output.

## Restore

To restore, use the `context-restore` skill. This skill only saves and lists.
