# Drill and practice standard v1.0 (2026-11-30, unreviewed lab draft)

Added after the owner read the first generated pages: the micro-drills gave no example of how to solve one, the practice bank was reading only, and the "more cards" section showed cards as plain text lines. The gate checks the parts marked **gate**; the rest is for the owner's reading.

## 1. Every micro-drill carries a worked example (gate)
`N. **Drill** *Example.* <a solved case: the command and what it prints on the shipped data> **Your turn.** <the task> **Check.** <the answer and why>`
- The example is a different, already solved case of the same skill, so the learner sees the shape of a good answer before trying.
- Every command quoted in an example (in backticks, starting with an allowed program, more than one word) must run on the shipped data and print something. The gate runs them.
- The task is concrete: name the file, the field or the output wanted. "Name the next action and its unit." is not a task.
- The check gives the answer and one sentence of reason. In the learner edition it is hidden until opened.

Bad (real, from a generated page):
~~~text
1. **Drill** Preview boundary. An analyst wants a source preview and a whole-snapshot frequency table. Name the next action and its unit. **Check.** Keep the preview separate from the full report.
~~~

Good (numbers checked on the shipped `access.log`):
~~~text
1. **Drill** *Example.* `awk '{print $9}' access.log | sort | uniq -c | sort -rn | head -n 1` prints `77 200`: the most common status is 200, seen 77 times. **Your turn.** Print the three most requested paths with their counts. **Check.** `awk '{print $7}' access.log | sort | uniq -c | sort -rn | head -n 3` prints 75 /admin, 66 /login and 27 /products/42: field 7 is the path, and `sort` must come before `uniq -c`.
~~~

## 2. The practice bank has hands-on labs (gate)
Section `## C8. Hands-on practice labs`, at least six, each:
```
### Practice lab P1. <title>
**Data.** `<file>`. **Task.** <what to find>. **Success looks like.** <the shape of the answer: one number, three lines, a sorted list>.
**Stuck?**
- Hint 1: ...   (a nudge that names no tool)
- Hint 2: ...   (the tool or field)
- Hint 3: ...   (a partial command)
- Hint 4: ...   (the full answer)
**Solution.**
```lab
$ <command>
```
```
- The learner does the task on the shipped data first. The solution block is run by the gate, so its output is real. In the learner edition it is hidden until opened.
- A practice lab is new work: no solution command may repeat a command from part 2 (gate).
- Each lab uses a different skill or a different file from the one before; at least one lab builds on a result the learner produced in an earlier practice lab.
- The practice bank is the learner's hands-on time: do not fill C8 with reading.

## 3. "More cards" shows the cards (learner edition)
The cards in a section such as `## C5. More cards` are shown in that section as flip cards, in place, with Got it / Again, and also in the deck at the top. A section that only lists text lines does not count as flashcards. The source stays one card per line (see the flashcard standard) so the gate and the Anki export can read it.

## 4. Quiz shape (gate)
```
**Q1.** <question>
- (A) <option> — Correct. <why it is right>
- (B) <option> — Incorrect. <why it fails>
- (C) <option> — Incorrect. <why it fails>
- (D) <option> — Incorrect. <why it fails>
```
Four options, exactly one marked `Correct.`, each explained after the dash. (`— right:` and `— wrong:` are accepted as the same marks.) The learner edition hides the marks and explanations behind one click per question; a quiz written any other way cannot be hidden and gives its answer away. Distractors come from real misconceptions.

## What the gate does not check
Whether an example teaches, whether a task is interesting, whether a practice lab is the right size. The owner reads a sample of every topic's drills and practice labs.
