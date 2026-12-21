# archonify

archonify turns a large agent skill into a deterministic [Archon](https://github.com/coleam00/Archon) workflow, plus a short wrapper skill that calls it.

A long `SKILL.md` asks an agent to follow many steps from memory. Agents skip steps, invent values that a script should compute, and pay to reread the whole file each time. archonify splits the skill into steps and assigns each step to the right tool:

- **code**: a Python script with a fixed rule (read git, compute a path, format a file, check a format).
- **judge**: an AI node that returns a typed answer.
- **caller**: work that only the calling session can do, such as summarizing its own conversation. The wrapper skill does it and passes the result in.
- **pause**: a question in the Archon attention queue, for actions that are hard to undo.
- **dropped**: boilerplate the new skill does not need, listed in the report with a reason.

The original skill stays in place. The new skill is named `<skill>-archon`. You set the suffix in `config.yaml`.

## How it works

```
load skill ──► write step ledger ──► check ledger ──(fail, max 3)──► fix ledger
                                          │
                          not a workflow? ─┴─► stop with the reason
                                          │
build workflow + scripts + fixtures + wrapper ──► verify ──(fail, max 3)──► fix
                                                     │
                               still failing? ───────┴─► ask a person
                                                     │
                                         commit + install
```

- The ledger check fails when any section of the source `SKILL.md` has no ledger row, so no step is lost.
- The fit check refuses a skill that is one big pattern (a style guide, reference text) with no step handoffs.
- The verify gate checks that every ledger step maps to a workflow node or to the wrapper, that the wrapper is under 80 lines and uses no harness-specific features, that the scripts compile, and that `archon validate workflows` and `archon workflow test` pass.

## Install

Needs Archon 0.20 or later (`archon doctor` passes), Python 3.11+, `uv` and git.

```bash
git clone https://github.com/blex2011/archonify && cd archonify
python3 pack/archonify/.shared/install.py --self .
```

This copies the pack to `${ARCHON_HOME:-~/.archon}/workflows/archonify/` and the `archonify` skill to `~/.agents/skills/archonify`, with a link in `~/.claude/skills/`. Codex, Pi, OpenCode and Gemini CLI read `~/.agents/skills/`. Claude Code reads `~/.claude/skills/`.

To change the install folders on one machine, create `pack/archonify/.shared/config.local.yaml` (git ignores it), for example `skill_home: ~/my-skills`.

## Use

Ask your agent: "archonify the context-save skill". Or run the workflow directly:

```bash
project="$(archon project add --path "$(git rev-parse --show-toplevel)" --json | sed -n 's/.*"id": "\([0-9a-f]*\)".*/\1/p' | head -1)"
archon workflow run --workflow archonify-skill --project "$project" --no-worktree \
  --input skill_path=~/.claude/skills/context-save --input out_root=$PWD/generated
```

Before the build, the run stops once if the source holds values that belong to one setup: absolute or home paths, private folder names, marker files, names, addresses. It lists each value with a proposal (keep, make an input, make a config setting, or drop). You approve, write changes as a comment, or reject to stop. The build then follows your answer, and its check fails when a value you planned away is still in the output.

The result goes to `generated/<skill>/`. When `out_root` is inside a git repo, the run commits the result there.

The result has these parts:

- `workflow/`: the Archon workflow, its scripts and its dry-run fixtures
- `skill/<skill>-archon/SKILL.md`: the wrapper skill
- `ledger.json`, `ledger-map.json`: every source step and where it runs now
- `site-values.json`: the final plan for each value that belongs to one setup
- `REPORT.md`: dropped steps, token rubric scores, hard-coded values and behavior changes

## Settings

`pack/archonify/.shared/config.yaml`:

| Key | Default | Meaning |
|---|---|---|
| `wrapper_suffix` | `-archon` | new skill name = source name + suffix |
| `min_steps` | `3` | fewest non-dropped steps for a skill to fit |
| `fix_loop_max` | `3` | rounds of build and fix before the run asks a person |
| `workflow_pack` | `archonified` | folder for generated workflows |
| `skill_home` | `~/.agents/skills` | where wrapper skills go |
| `skill_links` | `~/.agents/skills`, `~/.claude/skills` | folders that get a link |

## Example and results

`pack/archonify/.shared/examples/context-save/` is a hand-built conversion of the gstack `context-save` skill. The build step reads it as its example. `eval/` holds the A/B harness that compares a source skill with its `-archon` version on fixed cases, on Claude Code and Codex, scored by checks and a neutral judge (GLM 5.4 through Ollama, set with `JUDGE_MODEL`). See [RESULTS.md](RESULTS.md).

The session-handoff source skill and its converted versions are the author's own and are not in this repo. Its rows in RESULTS.md cannot be run again from here.

Before you run `eval/`: it starts Claude Code with `--permission-mode bypassPermissions` and Codex with `--dangerously-bypass-approvals-and-sandbox` in temporary test repos, and it deletes the test projects it makes under `~/.gstack/projects/`. Run it on a machine where that is acceptable.

## License

MIT. See [LICENSE](LICENSE) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
