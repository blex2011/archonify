---
name: context-save-archon
description: Save working context (Archon version of context-save). Use when the user says "save progress", "save state", "save my work", "context save", or asks to list saved contexts. Writes the same checkpoint file that context-restore reads, through a deterministic Archon workflow.
---

# context-save-archon

This skill saves the state of the current work session, or lists saved sessions. You write the summary. The Archon workflow `context-save-archon` reads git, writes the file and checks it. Do not change any code.

## Save

1. Fill this JSON from the conversation:

   ```json
   {"title": "3 to 6 words",
    "summary": "1 to 3 sentences: the goal and the current progress",
    "decisions": ["each choice made, with its reason"],
    "remaining": ["each next step, most important first"],
    "notes": ["gotchas, blocked items, open questions, things tried that failed"]}
   ```

   Put every decision, next step and blocker from the conversation into it. Use an empty list only when the conversation has none. If the user gave a title, use it.

2. Run this as ONE shell command, with the JSON in place of `<json>`. Keep the heredoc at the top level, not inside `$(...)`. The second line registers the repository with Archon once and prints the same id on every later run:

```bash
f="$(mktemp)"; cat > "$f" <<'JSON'
<json>
JSON
project="$(archon project add --path "$(git rev-parse --show-toplevel)" --json | sed -n 's/.*"id": "\([0-9a-f]*\)".*/\1/p' | head -1)"
archon workflow run --workflow context-save-archon --project "$project" --no-worktree \
  --input mode=save --input-file summary="$f" --input state_root="${GSTACK_STATE_ROOT:-$HOME/.gstack}"
rc=$?; rm -f "$f"; exit $rc
```

The run takes 10 to 30 seconds. Wait for this one command to finish (allow 120 seconds). Do not check processes, poll or read `archon --help`.

3. Show the user the `CONTEXT SAVED` block from the output.

If the run fails, show the user the error line from the output. Do not write the checkpoint file yourself.

## List

```bash
project="$(archon project add --path "$(git rev-parse --show-toplevel)" --json | sed -n 's/.*"id": "\([0-9a-f]*\)".*/\1/p' | head -1)"
archon workflow run --workflow context-save-archon --project "$project" --no-worktree \
  --input mode=list --input state_root="${GSTACK_STATE_ROOT:-$HOME/.gstack}"
```

Add `--input all=true` when the user asks for all branches. Show the table from the output.

## Restore

To restore, use the `context-restore` skill. This skill only saves and lists.
