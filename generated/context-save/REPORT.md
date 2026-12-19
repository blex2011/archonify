# context-save -> context-save-archon

Source: `gstack/context-save/SKILL.md`, 1028 lines (about 15.6k tokens). Wrapper: 58 lines.

## Steps

| Ledger step | Kind | Where it runs |
|---|---|---|
| detect-command | caller | wrapper skill picks `mode`, `title` and `all`; `resume`/`restore` stop in the wrapper, and the `bad-mode` cancel node catches any other mode |
| gather-state | code | `gather` (`gather_state.py`) |
| summarize-context | caller | wrapper skill writes the summary JSON file |
| compute-path | code | `write` (`write_checkpoint.py`) |
| write-file | code | `write` (`write_checkpoint.py`) |
| confirm-saved | code | `validate` (`validate_checkpoint.py`, the final format gate) |
| gather-saved-contexts | code | `list` (`list_checkpoints.py`) |
| display-table | code | `list` (`list_checkpoints.py`) |

`compute-path` and `write-file` share one script: the free-name check and the exclusive create (`open("x")`) happen in one process, so a same-second save cannot overwrite a file between two nodes.

## Dropped

- `frontmatter-and-triggers` (lines 1-31): host-session metadata. The trigger words moved to the wrapper's `description`.
- `gstack-preamble` (lines 32-783): host-session boilerplate (update checks, telemetry, plan mode, routing, question format, voice, artifacts sync). It applies to the calling session, not to a run.
- `role-and-hard-gate` (lines 784-794): persona text. The hard gate holds by structure: `mutates_checkout: false`, and no node edits the checkout.
- `compute-duration` (lines 846-867): `_TEL_START` and `PPID` belong to the calling session. The source omits the field when unknown, so the file has no `session_duration_s` and the report says `Duration: unknown`.
- `important-rules` (lines 1017-1028): restates rules that `write` (append-only, branch in frontmatter) and `validate` enforce. The Skill-tool note is host-session boilerplate.

## Token rubric

1. Load cost: source 1028 lines per use, wrapper 58 lines; the preamble (752 lines) is gone.
2. Model work that code can do: 0 left. Slug, path, title sanitize, file format, file list, sort, filter and table are Python.
3. Context per AI node: no AI nodes; the only model work is the caller's summary.
4. Model tier: no AI nodes, so no tier is used.
5. Retries: no loops. The only retry is the bounded file-name suffix loop (10 tries) in `write_checkpoint.py`.
6. Caller cost: the caller writes one 5-field JSON file and runs one command; it never reads git output or builds a path.

## Behavior changes

- Session duration is always unknown. The `session_duration_s` field is never written (the source allows this).
- The slug mirrors `gstack-slug` (slug cache, then origin owner-repo, then folder name, `[A-Za-z0-9._-]` allowlist). The state root comes from the `state_root` input (the wrapper passes `${GSTACK_HOME:-$HOME/.gstack}`), else `~/.gstack`. The `CLAUDE_PLUGIN_DATA` branch of `gstack-paths` is not mirrored.
- `files_modified` comes from `git status --porcelain -z`: the same entries as `git status --short`, but with renames reduced to the new path and no quoting of unusual names.
- Decision, remaining-work and note items are flattened to one line each. An empty list prints `- None.`.
- The source may ask the user for a title when none can be inferred. The wrapper never asks; it falls back to the summary title, then `untitled`.
- An unknown mode cancels the run with a pointer to `context-restore`.
- The final gate fails the run (exit 1, every failed check named) when the written file does not match the source format. The source had no check.
- In the list table, a title or branch longer than its column pushes the next column right, with a fixed 2-space gap. The source did not say what to do then.
- The slug cache key is the run's working directory (the repo root from `--cwd`). The source used the session's `pwd`. With no `origin` remote and a session in a subfolder, the two can pick different folder names.
- An empty branch name becomes `unknown`.
- The title is flattened to one line.
- The trigger `checkpoint` is not used: the source retired that name because it collided with a native `/rewind` alias.
