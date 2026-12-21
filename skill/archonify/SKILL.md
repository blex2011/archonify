---
name: archonify
description: Convert a large, step-based skill into a deterministic Archon workflow plus a short wrapper skill named <skill>-archon. Use when the user says "archonify <skill>", "archonify the X skill", "make X deterministic", or "turn this skill into an Archon workflow".
---

# archonify

This skill runs the Archon workflow `archonify-skill` on one skill folder. The workflow writes a step ledger, refuses a skill that has no real sequence of steps, builds the workflow, scripts, fixtures and wrapper skill, checks them, then commits and installs the result. The original skill stays in place.

## Steps

1. Find the skill folder: the folder that holds the `SKILL.md` whose `name:` matches the skill the user named. Look in the skill folders of the current agent (for example `~/.claude/skills/`, `~/.agents/skills/`, `~/.codex/skills/`). If two folders match, ask the user which one.

2. Pick the result folder. Use the folder the user names. Otherwise use `./generated` in the current folder.

3. Start the run from a git checkout. The first line registers the checkout with Archon once (outside git, use `--path "$PWD" --folder`). It takes 5 to 20 minutes:

   ```bash
   project="$(archon project add --path "$(git rev-parse --show-toplevel)" --json | sed -n 's/.*"id": "\([0-9a-f]*\)".*/\1/p' | head -1)"
   archon workflow run --workflow archonify-skill --project "$project" --no-worktree --no-follow \
     --input skill_path=<skill folder> --input out_root=<result folder>
   ```

4. Watch the run: `archon workflow attention --watch --json`. Act on the `needs` field of each line:
   - `answer`: a question waits. Read it with `archon workflow attention <run-id>`. If the question is easy and the files settle it, answer with `archon workflow answer --ref <ref> --choose <choice> --text "<reason>"`. The ref is in the item. If it needs the user's choice, ask the user, then answer.
   - The question about hard-coded values always goes to the user. It lists each value of the source that belongs to one machine, person or organization, with a proposal. Show the list as it is. Then answer with the user's words: `archon workflow answer --ref <ref> --choose approve --text "<user's changes, or nothing>"` to build, or `--choose reject` to stop. If the answer result does not say `continues: true`, run `archon workflow resume --run <run-id>`.
   - `look`: the run failed or stopped. Read `archon workflow get <run-id>` and tell the user the reason.

5. When the run ends, read `archon workflow get <run-id> --json`:
   - Cancelled by `not-a-workflow`: tell the user the skill is one big pattern with no step handoffs, so a workflow does not help. Show the `reason` from the ledger.
   - Completed: show the user the result folder, the new skill name, and the "Dropped" and "Behavior change" parts of `REPORT.md`. Tell the user that the new skill is installed and that the original skill did not change.

## Settings

The name suffix (default `-archon`), the fit rule, the fix-loop limit and the install folders are in `config.yaml` of the archonify pack (`${ARCHON_HOME:-~/.archon}/workflows/archonify/.shared/config.yaml`).
