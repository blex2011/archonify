# Results

Each row is one source skill on one harness. `original` runs the source skill. `archon` runs the
`-archon` wrapper skill made by archonify. Every run gets the same fixed transcript and test repo
(3 cases: small, medium, messy; 5 runs each). Tokens count the agent session plus the Archon run.
Checks are deterministic (one output file, right place, right format, no code change). The judge is
GLM 5.4 through Ollama; it sees the transcript, the repo and the saved file, never the arm.

| Skill | Harness | Arm | Runs | Checks pass | Median tokens | Median output tokens | Median seconds | Completeness | Accuracy | Usefulness | Judged |
|---|---|---|---|---|---|---|---|---|---|---|---|
| context-save | claude | archon | 15 | 15/15 | 169,599 | 1,159 | 55 | 9.9 | 10.0 | 9.9 | 15/15 |
| context-save | claude | original | 15 | 10/15 | 381,773 | 2,235 | 29 | 9.9 | 7.0 | 9.1 | 15/15 |
| context-save | codex | archon | 15 | 15/15 | 352,579 | 1,629 | 69 | 10.0 | 10.0 | 9.9 | 15/15 |
| context-save | codex | original | 15 | 15/15 | 637,515 | 2,883 | 75 | 9.9 | 6.2 | 9.1 | 15/15 |
| session-handoff | claude | archon | 15 | 15/15 | 256,965 | 2,327 | 50 | 9.9 | 7.8 | 8.7 | 15/15 |
| session-handoff | claude | archon-v1 | 15 | 2/15 | 364,095 | 4,944 | 272 | 10.0 | 8.5 | 9.5 | 2/15 |
| session-handoff | claude | original | 15 | 15/15 | 306,648 | 2,391 | 28 | 9.8 | 5.6 | 8.2 | 15/15 |
| session-handoff | codex | archon | 15 | 15/15 | 457,535 | 2,956 | 97 | 9.9 | 8.0 | 9.0 | 15/15 |
| session-handoff | codex | archon-v1 | 15 | 10/15 | 2,302,874 | 5,724 | 354 | 9.1 | 6.8 | 8.3 | 15/15 |
| session-handoff | codex | original | 15 | 15/15 | 235,312 | 1,881 | 51 | 9.9 | 8.4 | 9.3 | 15/15 |

## Failed checks

- context-save, claude, original: `right_place` failed 5 time(s)
- session-handoff, claude, archon-v1: `format` failed 13 time(s)
- session-handoff, claude, archon-v1: `one_file` failed 13 time(s)
- session-handoff, claude, archon-v1: `right_place` failed 13 time(s)
- session-handoff, codex, archon-v1: `no_code_change` failed 5 time(s)
- session-handoff, codex, archon-v1: `right_place` failed 5 time(s)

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
