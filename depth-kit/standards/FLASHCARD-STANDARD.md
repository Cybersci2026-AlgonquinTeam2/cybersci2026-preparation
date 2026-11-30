# Flashcard standard v1.0 (2026-11-30, unreviewed lab draft)

A flashcard is for retrieval practice and spaced review. Cards that can be answered by recognising a sentence teach nothing. These rules are checked by `tools/gate.py` (the three marked **gate**) or by the owner's reading (the rest).

## The line (gate)
`- [type][level] Front: <front> Back: <back>`
- `type` is one of `concept`, `cloze`, `scenario`, `contrast`, `trace`. `level` is `easy`, `medium` or `trap`.
- One card per line. Nothing else on the line: no tag after the back, no second sentence block. Rule tags (`{P6}` and so on) go on the section heading or a line of their own.

## Rules
1. **One fact per card.** The back answers one question. If the back needs "and", it is two cards.
2. **Size (gate).** Front at most 40 words, back at most 45 words.
3. **Stands alone.** The front makes sense without the page: no "the above", "this question", "the fixture row" without saying which. Name the file, the field number or the command.
4. **Cloze (gate).** A `cloze` front has exactly one blank, written `___`.
5. **Distinct (gate).** No two fronts share a run of 8 words. Several cards must not be built from one scenario: when a scenario earns a concept card, the other cards use a different scenario, different data or a different question about the idea.
6. **Test the idea, not the wording.** A `trap` card puts a plausible wrong answer in the front or makes the learner say why the tempting option fails. A `trace` card gives a small input and asks what a command prints or what changes at one stage, with the real answer from the sample data.
7. **Real data.** Numbers, field positions and outputs come from the shipped data files, never from memory. A command in a card must run.
8. **Plain words.** Short sentences. Define a term in the card that first uses it.
9. **Mix.** About a third each easy, medium, trap per set, and all five types.

## Bad and good (from a real page)
Five cards were built from one scenario, differing only in the question word:
- `[concept][easy] Front: What principle governs this question: find the missing path? Back: Only the second row meets the required exact status predicate.`
- `[cloze][easy] Front: One row has a successful status and the digits 404 in bytes. A second row has status 404 and a different byte count. My next action is to ___. Back: Use the status field for inclusion.`
- `[scenario][easy] Front: One row has a successful status and the digits 404 in bytes. A second row has status 404 and a different byte count. Explain the next valid step and why. Back: ...`

They share long runs of text (fails rule 5), the first front is not answerable alone (rule 3), and the back says "the second row" without saying which.
Better, each its own question on the shipped `access.log`:
- `[concept][easy] Front: Which field of a combined-format access.log line holds the HTTP status code? Back: Field 9 (awk '{print $9}').`
- `[cloze][easy] Front: To count how many requests returned each status, take field ___, sort it, then run uniq -c. Back: 9`
- `[trap][medium] Front: grep 500 access.log matches 25 lines of the sample file, but only 24 have status 500: one is a 301 whose size is 5009. How do you count only status 500? Back: Test field 9: awk '$9 == 500' | wc -l prints 24.`
- `[trace][medium] Front: What does awk '{print $9}' access.log | sort | uniq -c | head -n 2 print for the sample file? Back: 77 200 and 27 301 (count first, then status).`

## What the gate does not check
Whether a card is correct, interesting or well worded. The owner reads a sample of every topic's cards before the topic is accepted.
