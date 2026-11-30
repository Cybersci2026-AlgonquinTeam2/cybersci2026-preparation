# depth-kit: generate comprehensive learning content with local models

A copyable kit. It holds the standard, the topic package spec, a gate that measures what a page contains and runs its commands, a local-model generator, a cross-model critic with a planted-defect control, a skeleton builder for the cold start, and one complete reference topic. No hosted model is needed; none of the tools call the network except your own local model server.

## What is in the folder

| Path | What |
|---|---|
| `standards/PORTABLE-LEARNING-CONTENT-STANDARD.md` | the contract: principles, lanes, grounding, executable labs, gate, status ladder, local-model pipeline, adaptation steps |
| `standards/TOPIC-PACKAGE-SPEC.md` | the nine-file topic package and the minimum counts per move |
| `config/project.json` | **the one file you edit**: the eight replaceable items (domain, rule catalog, sources, lab sandbox, topic keywords, thresholds, forbidden facts, models) |
| `config/rule-catalog.json` | 60 learning, 32 visual and 18 practice-aid rules with stable ids; replace with your own |
| `config/credential-factory.project.json` | a ready profile for the credential content factory (forbidden facts, source captures, moderate thresholds) |
| `tools/gate.py` | the topic gate: structure, rule coverage, honesty, forbidden facts, grounding, copy limits, topic fit, and execution of every lab command (`--fill` writes the real outputs) |
| `tools/gen.py` | generates a candidate topic one unit at a time with retrieval, a structure-only format example, best-of-N and unit checks; writes `provenance.json` |
| `tools/new_topic.py` | creates a headed skeleton with every required element as a slot (cold start, stage 1) |
| `tools/make_pack.py`, `tools/retrieve.py` | build a source pack from local captures (command help, manual pages, text files) and retrieve the passages a unit needs |
| `tools/critic.py`, `tools/plant_defects.py`, `tools/critic_control.py` | cross-model review with quote-validated findings, and the control that proves a Critic can find planted defects |
| `tools/trial.sh`, `tools/summary.py` | generate N candidates, fill, gate, and print the pass table and the checks that fail most |
| `tools/gatelib.py`, `tools/kitconfig.py` | shared helpers: config loading, sandboxed lab execution, copy limits |
| `templates/` | topic spec, backlog, source-capture and forbidden-facts templates |
| `example/` | the reference topic `seed/K-GEN01` (nine files, 16,647 words), a topic spec for a trial topic, and a deterministic sample-data script |
| `tests/selftest.sh` | proves the install works (offline), and optionally one live generation and one critic control |
| `INSTALL-credential-factory.md` | step-by-step for dropping the kit into the credential content factory |
| `MANIFEST.sha256` | hashes of every kit file (for plans that bind tool hashes) |

## Requirements

Python 3.10 or newer (standard library only), bash, GNU coreutils and awk for the example labs, and for the live tools an Ollama-compatible server on a machine you control (`/api/chat`). Nothing else is installed.

## Five-minute check

```bash
bash tests/selftest.sh                                     # offline: gate, pack, retrieval, skeleton, defect planting
bash tests/selftest.sh http://127.0.0.1:11434 qwen3:8b     # adds one live unit and a critic control run
```

## Typical use

```bash
# 1. describe a topic (copy templates/topic-spec.template.json) and put its sources in a captures folder
# 2. skeleton for the cold start (the owner or the drafter fills the slots)
python3 tools/new_topic.py --spec specs/T-001.json --out topics/T-001
# 3. or generate candidates with the local drafter, fill labs by execution, gate, and see the pass table
bash tools/trial.sh specs/T-001.json example/seed/K-GEN01 qwen3:32b http://127.0.0.1:11434 10 runs/T-001
# 4. gate one topic by hand
python3 tools/gate.py topics/T-001 --spec specs/T-001.json --data data/T-001 --pack runs/T-001/pack.txt --seed example/seed/K-GEN01 --fill
# 5. cross-review a passing topic (and prove the Critic first)
python3 tools/critic_control.py topics/T-001 runs/critic --model qwen3:32b --url http://127.0.0.1:11434 --min-recall 0.5
python3 tools/critic.py topics/T-001 --out runs/T-001/findings.json --model qwen3:32b --probe
```

Every tool takes `--config PATH` (or the `DEPTHKIT_CONFIG` environment variable) to use another project file.

## What was tested, and what was not

**Tested** (offline self-test passes on Windows/WSL and on the Linux server): the gate passes the reference topic with 73 lab commands run; it rejects an empty skeleton; the pack builder, retrieval, skeleton builder, defect planting and the generator's helpers work; one live unit was generated with provenance recorded.

**Not proven yet:** (1) the model part of the Critic. Free-form review by an 8-billion-parameter model found 0 of 6 planted defects, so the Critic was rebuilt as narrow checks. Its mechanical checks are verified: they find 5 of the 6 planted defect types (recall 0.83) with 1 false alarm on the clean reference topic (since fixed). The per-sentence model check found none of the planted defects with either qwen3:8b (6 false alarms) or qwen3:32b (2 false alarms; run on CPU/RAM), so model findings are advisory only and never justify a status above `local-reviewed`. The one planted defect no check found was a negated sentence. Re-run `critic_control.py` on your own hardware before trusting any review. (2) Full candidates were generated and gated; none passes yet. qwen3:8b on CPU (3.7 h): 14,546 words, 22 checks failed. qwen3:32b on CPU (9 h, one pass): 9,503 words, 14 failed. A repair round on the 32B draft (only failing units regenerated, 11 h) reached 18,054 words but 17 failed: the model kept inventing claim quotes and copied the placeholder in the format example into lab commands. So code now does what a model cannot do reliably (`tools/fixers.py`, `tools/mastery.py`): it removes lab commands the sandbox refuses, removes tags outside the catalog, reshapes claim rows and turns any quote that is not an exact 8+ word run of the source into VERIFY, deletes skipped-step words, and builds the 11 mastery rows from a template (the model writes only one task sentence per row). Applied to the 32B draft with no new generation, this gives 18,888 words and 12 failed checks. A coverage-aware repair (each missing rule tag is assigned to the unit that owns it; units also need the tags and four-tier hint ladders their instructions name) brought rule coverage to a pass and the candidate to 8 failed checks. A failed model call once overwrote a real unit with a placeholder; gen.py and repair.py now keep the earlier unit. The current candidate still fails the gate (9 checks after restoring that unit): 18,272 words of 19,000, 18 of 22 figures, 10 of 16 four-tier hint ladders, mistake rows, quiz explanations, a few lab commands that exit non-zero and one other-topic file name. A count top-up (`tools/topup.py`: removes lab commands that do not run, adds one figure per unused visual rule, hint ladders, mistake rows and quiz explanations, rewrites other-topic file names; each piece is checked in code and the model writes only one short piece at a time) took the candidate from 9 failed checks to 1: the word count, 18,643 of 19,000. Caveats: that run's figures had unlabelled arrows and one lab question lost its only command; a second pass (labelled-arrow check, a restored lab, a stage-by-stage trace built from real command output) was still running when this was written and has not been read by the owner. Nothing here is reviewed. (3) The credential-factory profile has not been run inside the factory repository; section 3 of `INSTALL-credential-factory.md` lists what to check. (4) The thresholds are the pilot's; tune them on your first three topics.

## Licence and provenance

Written for the owner's own projects. The reference topic was drafted with a hosted model and edited; under the standard it is a format example, not a dependency. Do not store secrets, private evidence or copyrighted full text in `captures/`.

## The learner package and edition (added 2026-11-30)
A topic is not finished when the nine parts pass the gate: a learner must be able to do it alone.
- `tools/finalize.py TOPIC --spec SPEC --data DIR` copies the data files named in the spec into `TOPIC/data/` and writes `0-start-here.md` (what is in the folder, the files with size and checksum, how to run a lab, how to study). It never changes the nine parts. Run it before the gate.
- The gate (with `--spec`) now fails a package whose data files are missing, differ from the fixture the labs ran on, or are not named in `0-start-here.md`, and fails flashcard lines that are not written `- [type][level] Front: ... Back: ...`. Both were found on real pages: the first Codex page told learners to use "the supplied access.log" but shipped none, and the second wrote its cards in another shape.
- `tools/build_edition.py TOPIC --out EDITION` builds the learner edition from a finalized package: one page with a part menu, drill checks and quiz explanations hidden until opened, an interactive flip deck, `cards.apkg` and `cards.csv` for Anki, and the data folder. `tools/card_demos.py` writes the same cards in other formats (HTML details, Obsidian plugins, Logseq, RemNote, Notion, an MDX component, a standalone deck); its README says which were opened and which only follow the app's documented syntax.
- Checked: the flip deck was exercised in a browser; the `.apkg` was read back (96 notes); the gate check fails a package with no data, with a changed data file, and with no start-here file, and passes the finalized one. Not checked: the demo formats inside Obsidian, Logseq, RemNote and Notion; import of the `.apkg` into the Anki app.
- Flashcards follow `standards/FLASHCARD-STANDARD.md`, and the gate enforces four of its rules: the line shape (`Front: ... Back: ...`), front at most 40 words and back at most 45, exactly one blank per cloze, and no two fronts sharing an 8-word run. The distinctness rule was calibrated on real cards: the hand-built seed has 0 pairs that share an 8-word run, the first Codex page 62 and the second 8; a word-overlap threshold was rejected because it flagged 12 pairs in the seed. The standard's own examples were checked against the shipped data (one example was wrong at first and was replaced).
- Drill and practice standard (`standards/DRILL-AND-PRACTICE-STANDARD.md`), enforced with `--spec`: every micro-drill has `*Example.*` (its quoted commands must run on the shipped data), `**Your turn.**` and `**Check.**`; the practice bank ends with six hands-on practice labs (task, success shape, four hints, solution), none repeating a part 2 command. Checked with a synthetic compliant page (passes) and four broken copies (each fails exactly its own check). The reference seed predates this and is checked without `--spec`.
- The learner edition shows each cards section (part 1, part 3, `C5. More cards`) as flip cards in place, plus the global deck; practice-lab solutions are hidden like drill answers. Exercised in a browser: four independent decks, flip, Got it, Again, filter.
- The sample-data script now writes identical bytes on every platform (it wrote CR LF on Windows, which made a shipped data file differ from the Linux fixture; the new check caught that).
