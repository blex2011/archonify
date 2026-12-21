# context-save -> context-save-archon

Source: `gstack/context-save/SKILL.md`, 1028 lines (about 15.6k tokens). Wrapper: 63 lines.

## Steps

| Ledger step | Kind | Where it runs |
|---|---|---|
| hard-gate | code | `gather` takes the checkout fingerprint (HEAD, tracked diff, untracked files); `validate` fails the run if it changed |
| detect-command | caller | wrapper skill picks `mode`, `title` and `all`; `resume`/`restore` stop in the wrapper, and the `bad-mode` cancel node catches any other mode |
| resolve-checkpoint-dir | code | `gather` (`gather_state.py`): slug and checkpoint folder |
| gather-state | code | `gather` (`gather_state.py`) |
| summarize | caller | wrapper skill writes the summary JSON file |
| compute-path | code | `write` (`write_checkpoint.py`) |
| write-file | code | `write` (`write_checkpoint.py`) |
| confirm | code | `validate` (`validate_checkpoint.py`, the final format gate; prints CONTEXT SAVED) |
| list-gather | code | `list` (`list_checkpoints.py`) |
| list-display | code | `list` (`list_checkpoints.py`) |
| important-rules | code | `validate`: checkout unchanged, branch in frontmatter, no older save overwritten or deleted |

`compute-path` and `write-file` share one script: the free-name check and the exclusive create (`open("x")`) happen in one process, so a same-second save cannot overwrite a file between two nodes.

`gather` runs in both modes, because save and list need the same slug and folder.

## Dropped

- `when-to-invoke` (lines 1-31): trigger words and the `/checkpoint` rename note are for the host skill router. The wrapper has its own `description`.
- `gstack-preamble` (lines 32-783): update check, telemetry, onboarding, routing, vendoring warning, question format, brain sync, voice, writing style, checkpoint mode and plan footer. They belong to the calling session, not to saving context.
- `session-duration` (lines 846-867): needs `_TEL_START` from the dropped preamble or the caller's `PPID`. Inside a run the parent process is Archon. The source omits `session_duration_s` when it is unknown, so the file has no such field and the report says `Duration: unknown`.

## Token rubric

1. Load cost: source 1028 lines on every use; wrapper 63 lines. The 752-line preamble is gone.
2. Model work that code can do: 0 left. Slug, state root, path, title sanitize, file format, file list, sort, filter and table are Python.
3. Context per AI node: no AI nodes. The only model work is the caller's summary.
4. Model tier: no AI nodes, so no tier is used.
5. Retries: no loops. The only retry is the bounded file-name suffix loop (10 tries) in `write_checkpoint.py`.
6. Caller cost: the caller writes one 5-field JSON file and runs one command. It never reads git output or builds a path.

## Hard-coded values

All site-value rows of the ledger are `generic: true`, so `site-values.json` is `[]`. Final plan for each row:

| Value | Plan | How |
|---|---|---|
| `bin/gstack-slug` | keep | `gather_state.py` runs `gstack-slug` when it is on `PATH`; else the same rules in Python (slug cache, origin owner-repo, folder name) |
| `bin/gstack-paths` | keep | `gather_state.py` runs `gstack-paths` when it is on `PATH` and no `state_root` input is given; else `GSTACK_HOME`, else the home `.gstack` folder |
| `~/.gstack/projects/$SLUG` | keep | built under the resolved state root, so `context-restore` reads the same place |
| `checkpoints/` | keep | the scripts write and read `<state root>/projects/<slug>/checkpoints/` |
| `contexts/` | keep | text only; nothing uses it |
| `.claude/skills/gstack` | drop | dropped with the preamble; the helpers are found on `PATH`, not by install path |
| `~/.gstack/` | drop | dropped with the preamble; kept steps use the resolved state root |
| `$HOME/.gstack` | drop | dropped with the preamble and Artifacts Sync |
| `bin/gstack-question-` | drop | dropped with the preamble |
| `docs/askuserquestion-` | drop | dropped with the preamble |
| `.gbrain-source` | drop | dropped with the preamble |
| `$HOME/.gbrain/config.json` | drop | dropped with the preamble |
| `$HOME/.claude.json` | drop | dropped with the preamble; the skill must work in any harness |
| `scripts/question-registry.ts` | drop | dropped with the preamble |

## Behavior changes

- Order: the source gathers git state first and summarizes from it plus the conversation. Here the caller writes the summary from the conversation first, and the run gathers git state after it. The git facts in the file (branch, `files_modified`) come from the run, not from the caller.
- Session duration is always unknown. The `session_duration_s` field is never written (the source allows this).
- The helpers are found on `PATH`, not at a fixed install path. When they are missing, the Python fallback gives the same slug. The `CLAUDE_PLUGIN_DATA` branch of `gstack-paths` applies only when the helper is on `PATH`.
- The `state_root` input is optional. The wrapper passes it only when the user names a folder.
- `files_modified` comes from `git status --porcelain -z`: the same entries as `git status --short`, but with renames reduced to the new path and no quoting of unusual names.
- Decision, remaining-work and note items are flattened to one line each. An empty list prints `- None.`.
- The title sanitizer squeezes every run of `-` to one, as `tr -s ' \t' '-'` does.
- An unknown mode cancels the run with a pointer to `context-restore`.
- The final gate fails the run (exit 1, every failed check named) when the written file does not match the source format, when an older save was overwritten or deleted, or when the checkout changed during the run. The source had no check.
- The checkout fingerprint includes the size and mtime of untracked files. If another process touches the checkout during the run, the gate fails, but the written file stays (append-only).
- The checkout check ignores files inside the checkpoint folder, so a state root inside the repo does not fail the save.
- In the list table, a title or branch longer than its column pushes the next column right, with a fixed 2-space gap. The source did not say what to do then.
- The slug cache key is the run's working directory (the project root). The source used the session's `pwd`. With no `origin` remote and a session in a subfolder, the two can pick different folder names.
- An empty branch name becomes `unknown`.
- The title is flattened to one line.
- The trigger `checkpoint` is not used: the source retired that name because it collided with a native `/rewind` alias.
