# Step ledger

The ledger lists every instruction of a source skill as a row. Each row has a single kind. The `check_ledger.py` script reads it and fails when a section of the source has no row.

File: `ledger.json`. Shape:

```json
{
  "skill": "context-save",
  "purpose": "one sentence: what the skill produces and for whom",
  "steps": [
    {
      "id": "gather-state",
      "title": "Read git state",
      "source_lines": [812, 832],
      "kind": "code",
      "inputs": ["checkout"],
      "outputs": ["branch", "status", "files_modified"],
      "why": "the saved file must list the branch and changed files",
      "failure_mode": "agent invents the file list instead of reading git",
      "next": ["write-file"],
      "when": "",
      "loop": "",
      "drop_reason": ""
    }
  ]
}
```

## Site values

`site_values` is a second top-level list. It holds every value in the source (SKILL.md and its scripts) that may tie the skill to one machine, person or organization: absolute and home paths, folder names of a private setup, marker files, user and organization names, email addresses, hostnames, tools that only one setup has. `check_ledger.py` finds path-like values by pattern and fails when one has no row. List the values it cannot find too.

```json
{"value": "clients/", "source_lines": [107, 107], "what": "folder the skill refuses to write a handoff into",
 "generic": false, "plan": "config", "proposal": "a config list of folders to refuse, empty by default"}
```

- `value`: exact text of the source. A shorter value covers longer ones that contain it (`~/.gstack/` covers `~/.gstack/projects/`).
- `generic`: `true` when the value works the same on any machine that has the tool (`.git`, `docs/`, the documented home folder of the tool the skill is for). `false` when it belongs to the author's own setup.
- `plan`: `keep` (copy as is), `input` (a workflow input with no default), `config` (a setting with the source value or an empty value as default), `drop` (the new skill does not use it).
- `proposal`: one sentence on how the new skill handles the value.

The run shows every `generic: false` row to a person before the build. The person approves, changes the plans with a comment, or stops the run.

## Kinds

- `code`: a fixed rule settles it (read files, run git, count, format, compute a path, check a format). Becomes a `script:` node. A script never judges prose.
- `judge`: it needs judgment over text or code the run can read. Becomes an AI node with an `output_format` when a later node reads its answer.
- `caller`: it needs something only the calling session has, such as the conversation history, the user's intent, or the caller's process. The wrapper skill does it before the run and passes the result as a workflow input.
- `pause`: a person must decide, and the action is hard to undo or public. Becomes `wait: { attention: ..., form: approval }`. Easy questions are `caller` or `judge` rows, not `pause` rows.
- `dropped`: the new skill does not do it. `drop_reason` says why (for example: host-session boilerplate such as telemetry, update checks, question formats; or a field that cannot be computed inside a run). The report lists every dropped row.

## Flow fields

- `next`: ids of the rows that follow. Two or more ids with a `when` on each target is a branch.
- `when`: the condition that selects this row, in words that name an input or an earlier output (for example `mode == list`).
- `loop`: for a repeated block, the exit condition (for example `until every test passes, at most 3 times`).

## Fit rule

A skill fits when it has at least `min_steps` (config) rows that are not `dropped`, and at least one handoff: a row whose output is the input of a later row. A loop body and each branch count as steps. A skill that is a single big pattern (reference text, a style guide, a checklist with no handoffs) does not fit, even when it is long.
