# Figure standard v1.0 (2026-11-30, unreviewed lab draft)

Owner decision, 2026-11-30: figures are Mermaid diagrams, not text-box drawings. A Mermaid diagram is plain text in the source (so it can be diffed, checked and edited) and a drawn, labelled picture for the learner. A box-drawing block (`┌─┐ │ └─┘ ►`) is not a figure.

## The block
````
```mermaid
flowchart LR
  A["access.log"] -->|"awk field 9"| B["status codes"]
  B -->|"sort"| C["sorted"]
  C -->|"uniq -c"| D["counts"]
```
*Figure: a status count is four small steps.* `{V9}` `{fig:flow}`
In words: the log is cut to its status field, sorted so equal statuses sit together, then counted.
````
- **Caption line** straight after the block: `*Figure: ...*` then the rule tag(s) `{V..}` and the kind `{fig:kind}`, at the end of the line.
- **"In words:"** one sentence after the caption that says the same thing without the picture (for a screen reader, a printout and a failed render).

## Rules (gate unless marked)
1. **Mermaid only (gate).** With a spec the gate fails any plain ``` block that contains box-drawing characters. Directory trees and command output are not diagrams: put them in a `text` block without box characters, or in a `lab` block.
2. **Count (gate).** At least the configured minimum of Mermaid figures per topic (22 for the pilot).
3. **Known type (gate).** The first line is one of `flowchart`, `graph`, `sequenceDiagram`, `stateDiagram-v2`, `erDiagram`, `classDiagram`, `mindmap`, `timeline`, `journey`, `pie`, `quadrantChart`.
4. **At most 9 nodes (gate)** (flowchart, graph, state, class, er) or 6 participants (sequence). A bigger idea is two figures.
5. **Every edge is labelled (gate).** `A -->|"label"| B` or `A -- label --> B`; every sequence message has text after the colon; every state transition has a label (the arrow out of `[*]` is the exception).
6. **No scripts (gate).** No HTML, `click`, `callback`, `javascript:`, `<script>`, `<img>`, `<iframe>`.
7. **Plain ids, quoted labels.** Node ids are letters, digits and underscores; a label with spaces or punctuation goes in double quotes: `A["field 9"]`. Labels are at most about 40 characters. Direction `LR` for a pipeline, `TD` for a decision or a tree.
8. **Pick the type that fits the idea (owner reads).** A pipeline or process or decision: `flowchart`. Who does what in what order (you, the shell, a tool): `sequenceDiagram`. Something that changes state (a row, a stream, a session): `stateDiagram-v2`. A data shape: `erDiagram` or `classDiagram`. A concept map: `mindmap`. Do not use one type for every figure; the kind tags `{fig:...}` must show variety.
9. **One idea per figure, and it earns its place (owner reads).** A figure that restates the sentence above it does not count in spirit even if it counts in the gate.
10. **Real data.** A figure that shows a number or a result uses the shipped data.

## Rendering and its honest limit
The learner edition renders each block with the Mermaid library. The library is bundled so diagrams draw offline: `tools/fetch_mermaid.py` downloads the pinned version (11.4.1, MIT) once and keeps it only if its size and sha256 match what the CDN publishes for that exact version; `build_edition.py` copies it into the edition's `vendor/` folder. If the bundled copy is missing the page tries the public CDN, and if that fails too it leaves the diagram source visible with a note, so nothing is lost. The gate checks the structure above; it does not render the diagram. A diagram can pass the gate and still fail to draw (a stray character in a label): the edition then shows the source for that diagram and the owner's read catches it.
**Render check (done once, record it again when the library version changes):** the 27 diagrams of a real generated page (K-LOG01, 23 flowcharts, 2 state, 1 sequence, 1 class) were loaded from a local web server with the bundled library and all 27 drew as SVG, none fell back. Opening a page by `file://` works in an ordinary browser; some preview panes load pages as static snapshots and cannot resolve the `vendor/` file, which is a limit of the pane, not of the page.
