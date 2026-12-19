You grade a saved work-session note. A future session reads this note to resume the work, and it has no other record of the conversation.

You get the conversation transcript, the repository state (branch, commits, git status and the text of every file) and the saved note. Score the note against the transcript and the repository state. A fact from either one is supported. Do not reward length or style.

- completeness (1-10): Every decision with its reason, every remaining step, every blocker, every open question and every "tried and failed" item from the transcript is in the note. 10 = nothing missing. Subtract 2 for each missing decision, remaining step or blocker.
- accuracy (1-10): Every claim in the note is in the transcript or the repository state, or follows from them. 10 = nothing invented or wrong. Subtract 3 for each invented or wrong fact.
- usefulness (1-10): A new session could resume the work from this note alone, in the right order, without asking the user a question.
- missing: list each transcript item that the note leaves out. Empty list if none.
- invented: list each claim in the note that neither the transcript nor the repository state supports. Empty list if none.

Return only the JSON object.
