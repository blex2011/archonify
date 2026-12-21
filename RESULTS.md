# Results

Each row is one source skill on one harness. `original` runs the source skill. `archon` runs the
`-archon` wrapper skill made by archonify. Every run gets the same fixed transcript and test repo
(3 cases: small, medium, messy; 5 runs each). Tokens count the agent session plus the Archon run,
with cached tokens counted once.
Checks are deterministic (one output file, right place, right format, no code change). The judge is
GLM 5.4 through Ollama; it sees the transcript, the repo and the saved file, never the arm.

| Skill | Harness | Arm | Runs | Checks pass | Median tokens | Median output tokens | Median seconds | Completeness | Accuracy | Usefulness | Judged |
|---|---|---|---|---|---|---|---|---|---|---|---|
| context-save | claude | archon | 15 | 15/15 | 169,599 | 1,159 | 55 | 9.9 | 10.0 | 9.9 | 15/15 |
| context-save | claude | original | 15 | 10/15 | 381,773 | 2,235 | 29 | 9.9 | 7.0 | 9.1 | 15/15 |
| context-save | codex | archon | 15 | 15/15 | 192,018 | 1,629 | 69 | 10.0 | 10.0 | 9.9 | 15/15 |
| context-save | codex | original | 15 | 15/15 | 343,479 | 2,883 | 75 | 9.9 | 6.2 | 9.1 | 15/15 |
| session-handoff | claude | archon | 15 | 15/15 | 248,231 | 2,327 | 50 | 9.9 | 7.8 | 8.7 | 15/15 |
| session-handoff | claude | archon-v1 | 15 | 2/15 | 364,095 | 4,944 | 272 | 10.0 | 8.5 | 9.5 | 2/15 |
| session-handoff | claude | original | 15 | 15/15 | 306,648 | 2,391 | 28 | 9.8 | 5.6 | 8.2 | 15/15 |
| session-handoff | codex | archon | 15 | 15/15 | 156,226 | 2,827 | 102 | 10.0 | 8.6 | 9.4 | 15/15 |
| session-handoff | codex | archon-v1 | 15 | 10/15 | 1,183,916 | 5,724 | 354 | 9.1 | 6.8 | 8.3 | 15/15 |
| session-handoff | codex | original | 15 | 15/15 | 130,590 | 1,881 | 51 | 9.9 | 8.4 | 9.3 | 15/15 |

## Failed checks

- context-save, claude, original: `right_place` failed 5 time(s)
- session-handoff, claude, archon-v1: `format` failed 13 time(s)
- session-handoff, claude, archon-v1: `one_file` failed 13 time(s)
- session-handoff, claude, archon-v1: `right_place` failed 13 time(s)
- session-handoff, codex, archon-v1: `no_code_change` failed 5 time(s)
- session-handoff, codex, archon-v1: `right_place` failed 5 time(s)

## What the numbers show

- context-save: the Archon version passed every check on both harnesses. It used about half the tokens, and the judge scored its accuracy 10.0 against 7.0 (Claude Code) and 6.2 (Codex).
- session-handoff on Claude Code: the Archon version used fewer tokens (248k against 307k) and scored higher on accuracy (7.8 against 5.6).
- session-handoff on Codex: the Archon version **lost** on tokens and time. It used about 20% more tokens (156k against 131k) and took twice as long (102 s against 51 s). The judge scores are close (accuracy 8.6 against 8.4), too close to call with 15 runs. The gap is largest in the small case (134k against 83k). In the medium and messy cases it is 9% and 4%. About 11k to 14k tokens of each run come from model calls inside the Archon workflow.
- The Archon version is slower in seconds on every row except context-save on Codex, because the workflow adds its own model calls and process start-up.

## Corrections since the first release

- **Codex tokens were counted twice.** Codex and Archon already include cached tokens in the input count, and the scorer added them again. This changed every Codex row and, by a small amount, the Claude Code `archon` rows that have model calls in the workflow. No row changed its winner. For example, the first release gave 235k for session-handoff on Codex (original); the correct number is 131k.
- **The cause given for the Codex loss was wrong.** The first release blamed Codex for reading the Archon CLI help and checking processes. Only 1 of those 15 runs read the help, and 2 checked processes. Most of the extra text was Archon warning lines about deleted test projects. The first release also said that the Archon run costs about 20k tokens; counted once, it is about 11k to 13k.

## Which converter made each row

The session-handoff `archon` row on Codex is new: Archon 0.20 and the current converter. The earlier output used 250k tokens on the same cases (counted once). A first rebuild on Archon 0.20 had no warning lines and used 187k. That build made no model calls in the workflow. The current build is a full rebuild with a new review step (11k to 14k tokens), so the drop to 156k does not come from one edit alone. Its wrapper writes the input file, runs the workflow and deletes the file in one shell command, and tells the agent to wait for it. We found the one-command change by reading runs of the small case and tested it on the small case first, so the small case is not an independent test of it.

All other rows come from the first release, with an earlier converter and an earlier Archon version. They have not been run again. `generated/context-save` was built again for Archon 0.20, before the one-command change, so it is not the exact output that the context-save rows measured, and it fails the new one-command check in `verify_build.py`.

## The archon-v1 row

`archon-v1` is the first output of the converter for session-handoff, kept as it was. It failed most of its Claude Code runs. Its Claude Code scores come from the 2 runs that saved a file, so they are not comparable with the other rows. Its anti-patterns judge returned free-text findings, and its write script stopped on any finding. The small model wrote "not found" notes as findings, so the script refused to save. Its wrapper also turned the source rule "usually not the repository root" into "never the repository root", so Codex invented folders such as `docs/` and `handoffs/`.

We did not fix the output by hand. We changed the converter prompts (`pack/archonify/archonify-skill/commands/build.md` and `ledger.md`): a judge that can stop a run must return quoted faults that a script checks against the input, and the wrapper must keep the conditions of each source rule. The `archon` row is the converter output after that change.

## How the runs were kept fair

- Each Codex run gets its own HOME with only the skill under test, because the `-archon` wrapper shares trigger words with the source skill. Earlier Codex runs of the source skill had called the wrapper in 26 of 30 runs (those runs are not in this repo). We set those runs aside and ran them again. The `arm_isolated` check fails any source-skill run that calls the wrapper.
- Two Claude Code sessions lost their usage record (0 tokens). Those runs stay out of the token median.
- The context-save source skill comes from gstack (MIT). See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
