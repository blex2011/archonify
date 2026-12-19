
## What the numbers show

- context-save: the Archon version passed every check on both harnesses. It used about half the tokens, and the judge scored its accuracy 10.0 against 7.0 (Claude Code) and 6.2 (Codex).
- session-handoff on Claude Code: the Archon version used fewer tokens (257k against 307k) and scored higher on accuracy (7.8 against 5.6).
- session-handoff on Codex: the Archon version **lost**. It used about twice the tokens (458k against 235k), took longer (97 s against 51 s), and scored a little lower on accuracy (8.0 against 8.4). The Archon run itself costs about 20k tokens in each run (from the Archon run logs; the per-run files are not in this repo). The extra tokens come from the Codex session around it: Codex reads the Archon CLI help, checks processes while the workflow runs, and reads the result file again. We have not fixed this yet.
- The Archon version is slower in seconds on every row except context-save on Codex, because the workflow adds its own model calls and process start-up.

## The archon-v1 row

`archon-v1` is the first output of the converter for session-handoff, kept as it was. It failed most of its Claude Code runs. Its Claude Code scores come from the 2 runs that saved a file, so they are not comparable with the other rows. Its anti-patterns judge returned free-text findings, and its write script stopped on any finding. The small model wrote "not found" notes as findings, so the script refused to save. Its wrapper also turned the source rule "usually not the repository root" into "never the repository root", so Codex invented folders such as `docs/` and `handoffs/`.

We did not fix the output by hand. We changed the converter prompts (`pack/archonify/archonify-skill/commands/build.md` and `ledger.md`): a judge that can stop a run must return quoted faults that a script checks against the input, and the wrapper must keep the conditions of each source rule. The `archon` row is the converter output after that change.

## How the runs were kept fair

- Each Codex run gets its own HOME with only the skill under test, because the `-archon` wrapper shares trigger words with the source skill. Earlier Codex runs of the source skill had called the wrapper in 26 of 30 runs (those runs are not in this repo). We set those runs aside and ran them again. The `arm_isolated` check fails any source-skill run that calls the wrapper.
- One Claude Code session lost its usage record (0 tokens). That run stays out of the token median.
- The context-save source skill comes from gstack (MIT). See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
