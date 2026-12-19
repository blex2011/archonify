# context-save -> context-save-archon

## Steps

| Ledger step | Kind | Where it runs |
|---|---|---|
| hard-gate | code | `validate` (git status must not change) |
| detect-mode | caller | wrapper skill picks `mode` |
| gather-state | code | `gather` |
| summarize | caller | wrapper skill writes the summary JSON |
| write-file | code | `write` |
| confirm | code | `validate` |
| list-gather, list-display | code | `list` |
| rules | code | `write` (append-only) and `validate` |

## Dropped

- preamble: lines 1-783, host-session boilerplate (telemetry, update checks, routing, question format, voice, sync).
- duration: needs the caller's process; the original omits it when unknown.

## Token rubric

1. Load cost: the source is 1028 lines; the wrapper is 50 lines.
2. Model work that code can do: 0 steps left (git, path, format, list are scripts).
3. Context per AI node: no AI nodes.
4. Model tier: not used.
5. Retries: none needed.
6. Caller cost: the caller writes one small JSON summary.

## Behavior change

- The slug comes from `gather_state.py` (origin owner-repo, else folder name), so a missing gstack helper no longer gives the folder name "unknown".
- Session duration is always "unknown".
