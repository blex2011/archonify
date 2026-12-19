Write the step ledger for one skill.

Read these files:
- The skill source, line-numbered: `$ARTIFACTS_DIR/source.md`. The first FILE block is SKILL.md. Line numbers in the ledger refer to SKILL.md.
- The ledger format and kinds: `$PACK_DIR/.shared/ledger-schema.md`.
- A finished example ledger: `$PACK_DIR/.shared/examples/context-save/ledger.json`. It shows the level of detail. Do not copy its rows.
- The result of the last ledger check, if there is one: `$ARTIFACTS_DIR/ledger-check.json`. If it lists errors or uncovered headings, fix exactly those in this pass and keep the rows that were correct.

Write `$ARTIFACTS_DIR/ledger.json`.

Rules:
- Give every heading of SKILL.md (outside code fences) a row whose `source_lines` range contains it. A long block of boilerplate can be one `dropped` row.
- Find the real sequence. A skill with many rules is not a workflow unless it steps through them. A series of patterns, each with its own input and output, is a workflow. Record loops in `loop` and branches with `next` and `when`.
- Give each row one kind. Use `code` for anything a fixed rule settles. Use `caller` for anything that needs the conversation, the user's intent or the caller's process. Use `pause` only for an action that is hard to undo or public. A choice the source asks the agent to make from facts on disk (which folder, which file, which branch) is `code`, even when the source words it as agent judgment: the script reads git and the filesystem, and the caller only passes what it alone knows. Each `code` row also records the fallback the source gives when its input is empty (no changed files, no prior file), so the script never stops for a case the source handles.
- Fill `site_values` (see the schema file). Read every FILE block, not only SKILL.md. Never copy a private value into the new skill without a row: a value that only works on the author's machine makes the new skill fail or leak on any other machine. Propose `keep` only for generic values. For a private value, propose `config` when other users need a value of the same kind, `input` when it changes on each run, and `drop` when the skill works without it.
- Use the words of the source skill for titles. Do not invent terms.
- Do not write any file other than `$ARTIFACTS_DIR/ledger.json`.

Then answer with the JSON fields: `fit` (true when the skill meets the fit rule in the schema file), `reason` (one sentence, citing the step count and the handoffs).
