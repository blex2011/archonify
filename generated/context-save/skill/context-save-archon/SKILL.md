---
name: context-save-archon
description: Save working context (Archon version of context-save). Use when the user says "save progress", "save state", "context save", "save my work", or asks to list saved contexts ("context-save list"). Writes the same checkpoint file that context-restore reads, through the deterministic Archon workflow context-save-archon.
---

# context-save-archon

This skill saves the state of the current work session, or lists saved sessions.
You write the summary. The Archon workflow `context-save-archon` reads git, computes the path, writes the file and checks it.
Do not change any code.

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
    "remaining": ["each next step, most important first"],
    "notes": ["gotchas, blocked items, open questions, things tried that failed"]}
   ```

   Put every decision, next step and blocker from the conversation into the file.
   Use an empty list only when the conversation has none.
   Do not copy the git log into the summary. The workflow reads git itself.

2. Run this command. Replace `<json>` with the temp path. Add `--input title="<title>"` only when the user typed a title:

   ```bash
   archon workflow run context-save-archon --cwd "$(git rev-parse --show-toplevel)" --no-worktree \
     --input mode=save --input-file summary=<json> \
     --input state_root="${GSTACK_HOME:-$HOME/.gstack}"
   ```

3. Show the user the `CONTEXT SAVED` block from the output. Delete the temp file.

If the run fails, show the user the error lines from the output.
Do not write the checkpoint file yourself.

## List

```bash
archon workflow run context-save-archon --cwd "$(git rev-parse --show-toplevel)" --no-worktree \
  --input mode=list --input state_root="${GSTACK_HOME:-$HOME/.gstack}"
```

Add `--input all=true` when the user typed `--all`. Show the table from the output as it is.

## Restore

To restore, use the `context-restore` skill. This skill only saves and lists.
