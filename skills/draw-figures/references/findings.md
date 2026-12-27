> **Use when** `figures.py check` lists a finding whose own words do not say what to do.

# Findings and their fixes

`PROBLEM` blocks. `WARN` is fixed, or its reason is given. `NOTE` is advice. Fix the drawing, never the number or the list that shows it wrong, and run the check again after every fix.

## Read from the file

| Finding | Fix |
|---|---|
| `not-drawn`, `extra-file` | Draw `fig-N.svg` for the mark; remove a file whose mark is gone. |
| `mark-not-alone`, `mark-too-short` | Give the `Figure:` line its own paragraph and a sentence that states the claim. |
| `not-xml` | `&amp;` for `&`, `&lt;` for `<`, every tag closed, no two hyphens in a row inside a comment. |
| `no-xmlns`, `no-viewbox`, `a11y-missing`, `id-differs`, `typed-size`, `too-wide` | Copy the root of the example in `figure-file.md`. |
| `label-differs` | Copy the mark's sentence into the `aria-label`. |
| `unscoped-id`, `duplicate-id`, `unscoped-style`, `unresolved-ref` | Start each id with `fig-N-` and each selector with `#fig-N`, and point every `url(#…)` at an id of this file. |
| `raw-color`, `typed-font`, `at-rule` | Read a token; the file holds no colour, font name or media query of its own. |
| `banned-element`, `external-ref` | Draw it with plain shapes inside this one file. |
| `text-too-small` | 12 units or more. |
| `new-numbers` | Write the text's number. A number worked out from the text's numbers goes into the mark's block of a brief (`figures.py brief TEXT`), on the `data:` line, with how it was worked out in parentheses. |
| `new-words` (NOTE) | Read each word: one that explains stays; a name, a piece of code or a fact that the text lacks goes. |
| `words-few` (WARN) | The figure names its parts and explains none: add to each what happens there. |
| `words-many`, `label-long` (WARN) | Take out the parts that the claim does not need; break a long line in two. |
| `value-mismatch` | Work out the length, the dash or the count from the number again. |
| `value-not-in-text` | The `data-value` is not a number of the text. |
| `values-not-marked`, `value-no-track`, `value-no-scale`, `value-scale-unclear` (WARN) | Put `data-value` on each shape that draws a number, draw the whole as a track under a share, and give bars on one scale one thickness. |
| `brief-…`, `value-not-drawn` | The brief and the figure disagree: run `brief` again, fill the empty field, or draw the value it lists. |

## Measured in the browser

| Finding | Fix |
|---|---|
| `outside-viewbox` | Move the shape in, or make the canvas higher. |
| `text-collision` | Move one label: give it its own row, or put it on the other side. |
| `split-label` (WARN) | Two lines of one label are one `<text>` with a `<tspan>` for each line. |
| `text-overflows-container` (WARN) | Widen the box or break the line. |
| `line-through-text` (WARN) | Move the label off the line. |
| `edge-through-node` | Lead the arrow around the box, in horizontal and vertical pieces. |
| `manifest-edge-mismatch` | The arrow does not run as the `edges:` comment says: it is reversed, or it starts or ends at another side. |
| `manifest-…`, `edge-not-in-manifest` | List every arrow as `a.R → b.L`, with the `data-name` of each box. An arrow that only points at a spot stays off the list: say so. |
| `arrowhead-hidden`, `arrow-buried` | Draw arrows after the boxes, and end them 3 units before the edge. |
| `arrow-into-void` (NOTE) | End it at a shape, unless it is an axis. |
| `node-gap` (WARN) | 24 units or more between two boxes. |
| `zone-invisible` (WARN) | Give a pale area an outline and a label. |
| `dead-canvas` (WARN) | Cut the empty part of the `viewBox`, or spread the parts over it. |
