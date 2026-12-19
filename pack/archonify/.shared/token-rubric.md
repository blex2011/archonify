# Token efficiency rubric

Score the source skill and the planned workflow on each line. The report gives each score and a single line of evidence.

1. Load cost: lines of the source the calling agent reads on every use. The wrapper skill must be under 80 lines. Shared boilerplate (preambles, telemetry, routing tables, question-format rules) is a `dropped` row unless the job needs it.
2. Model work that code can do: each step where an agent computes a path, formats a file, parses JSON, counts, or runs a fixed command list. Each one becomes a script. Target: zero.
3. Context per AI node: each AI node reads only the files and fields it needs, named in its prompt. No node reads the whole source skill.
4. Model tier: each AI node uses the smallest tier that can do its job (`small` for classification and extraction, `medium` for writing, `large` only for design or hard judgment).
5. Retries: each loop has a deterministic exit (`until_bash` or a boolean field) and a `max_iterations` from config.
6. Caller cost: the wrapper asks the calling agent to write only what it alone knows (the `caller` rows), as a compact JSON file.

Expected result: the converted skill uses fewer total tokens per use than the source on the same input, and fewer output tokens.
