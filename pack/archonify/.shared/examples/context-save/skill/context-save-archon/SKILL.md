---
name: context-save-archon
description: Save working context (Archon version of context-save). Use when the user says "save progress", "save state", "save my work", "context save", or asks to list saved contexts. Writes the same checkpoint file that context-restore reads, through a deterministic Archon workflow.
---

# context-save-archon

This skill saves the state of the current work session, or lists saved sessions. You write the summary. The Archon workflow `context-save-archon` reads git, writes the file and checks it. Do not change any code.

## Save

1. Write a JSON file to a new temp path (for example from `mktemp`). Fill it from this conversation. Use this shape:

   ```json
   {"title": "3 to 6 words",
    "summary": "1 to 3 sentences: the goal and the current progress",
    "decisions": ["each choice made, with its reason"],
    "remaining": ["each next step, most important first"],
    "notes": ["gotchas, blocked items, open questions, things tried that failed"]}
   ```

   Put every decision, next step and blocker from the conversation into the file. Use an empty list only when the conversation has none. If the user gave a title, use it.

2. Run this command from the repository root. Replace `<json>` with the temp path:

   ```bash
   archon workflow run context-save-archon --cwd "$(git rev-parse --show-toplevel)" --no-worktree \
     --input mode=save --input-file summary=<json> --input state_root="${GSTACK_STATE_ROOT:-$HOME/.gstack}"
   ```

3. Show the user the `CONTEXT SAVED` block from the output. Delete the temp file.

If the run fails, show the user the error line from the output. Do not write the checkpoint file yourself.

## List

```bash
archon workflow run context-save-archon --cwd "$(git rev-parse --show-toplevel)" --no-worktree \
  --input mode=list --input state_root="${GSTACK_STATE_ROOT:-$HOME/.gstack}"
```

Add `--input all=true` when the user asks for all branches. Show the table from the output.

## Restore

To restore, use the `context-restore` skill. This skill only saves and lists.
