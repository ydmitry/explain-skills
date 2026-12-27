> **Use when** a figure is drawn: read it whole, once, before the first `<svg>`. `findings.md` has the fix for a finding of the check.

# The figure file

One file for one mark: `fig-N.svg`, a single `<svg>`. You choose the picture; this file holds what the script and the page rely on.

## A whole one

```xml
<svg xmlns="http://www.w3.org/2000/svg" id="fig-1" viewBox="0 0 720 300" role="img"
     aria-label="A payment retried with the same key is charged once; without a key it is charged twice.">
  <!-- edges: send1.R → first1.L | first1.R → second1.L | send2.R → first2.L | first2.R → second2.L -->
  <defs>
    <style>
      #fig-1 .h    { font-size: 15px; font-weight: 700; }
      #fig-1 .b    { font-size: 13px; font-weight: 700; }
      #fig-1 .t    { font-size: 13px; }
      #fig-1 .dim  { fill: var(--text-dim); }
      #fig-1 .card { fill: var(--bg); stroke: var(--muted-line); }
      #fig-1 .good { fill: var(--ok-zone); stroke: var(--ok); stroke-width: 1.5; }
      #fig-1 .bad  { fill: var(--error-zone); stroke: var(--error); stroke-width: 1.5; }
      #fig-1 .gi   { fill: var(--ok-ink); }
      #fig-1 .bi   { fill: var(--error-ink); }
      #fig-1 .edge { stroke: var(--muted); stroke-width: 1.5; }
    </style>
    <marker id="fig-1-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M0 0 L10 5 L0 10 z" style="fill:var(--muted)"/>
    </marker>
  </defs>

  <text class="h" x="20" y="28">Same key on the retry</text>
  <rect class="card" data-name="send1" x="20" y="44" width="180" height="76" rx="8"/>
  <text class="b" x="34" y="66">Client</text>
  <text class="t dim" x="34" y="88">gets no answer</text>
  <line class="edge" x1="200" y1="82" x2="237" y2="82" marker-end="url(#fig-1-head)"/>
  <rect class="card" data-name="first1" x="240" y="44" width="200" height="76" rx="8"/>
  <text class="b" x="254" y="66">First request</text>
  <text class="t dim" x="254" y="88">charges the card,<tspan x="254" dy="18">stores the result</tspan></text>
  <line class="edge" x1="440" y1="82" x2="477" y2="82" marker-end="url(#fig-1-head)"/>
  <rect class="good" data-name="second1" x="480" y="44" width="220" height="76" rx="8"/>
  <text class="b gi" x="494" y="66">✓ Retry: charged once</text>
  <text class="t" x="494" y="88">known key: the stored<tspan x="494" dy="18">result comes back</tspan></text>

  <line x1="20" y1="146" x2="700" y2="146" style="stroke:var(--muted-line)" stroke-dasharray="4 4"/>

  <text class="h" x="20" y="178">No key</text>
  <rect class="card" data-name="send2" x="20" y="194" width="180" height="76" rx="8"/>
  <text class="b" x="34" y="216">Client</text>
  <text class="t dim" x="34" y="238">gets no answer</text>
  <line class="edge" x1="200" y1="232" x2="237" y2="232" marker-end="url(#fig-1-head)"/>
  <rect class="card" data-name="first2" x="240" y="194" width="200" height="76" rx="8"/>
  <text class="b" x="254" y="216">First request</text>
  <text class="t dim" x="254" y="238">charges the card</text>
  <line class="edge" x1="440" y1="232" x2="477" y2="232" marker-end="url(#fig-1-head)"/>
  <rect class="bad" data-name="second2" x="480" y="194" width="220" height="76" rx="8"/>
  <text class="b bi" x="494" y="216">✗ Retry: charged twice</text>
  <text class="t" x="494" y="238">it looks like a new payment</text>
</svg>
```

Take its attributes and its way of naming, not its layout: another claim has another picture.

## What the script and the page rely on

- **The root** has `xmlns`, `id="fig-N"`, a `viewBox`, `role="img"`, and an `aria-label` that is the mark's sentence word for word. No `width` or `height`: `place` writes them.
- **720 wide,** the width of a text column, and as high as the content needs. A text that is mainly read on a phone gets figures 400 wide with their parts stacked.
- **Text is 12 units or more,** 13 to 15 for most of it.
- **Every other id starts with `fig-N-`, and every selector with `#fig-N`,** so several figures can stand in one page.
- **It stands alone and still:** no script, `foreignObject`, gradient, animation, media query or link to another file.

## Colours and fonts are tokens

The figure turns with a light and a dark screen because it types no colour. Write a token in a class or in `style=`.

| Token | For |
|---|---|
| `--surface` | the ground, painted for you: draw no background |
| `--bg` | a card or a node that stands out from the ground |
| `--muted-line`, `--border` | outlines and dividers |
| `--text`, `--text-dim` | words |
| `--muted` | arrows, and the state before |
| `--ok`, `--error`, `--warn` | a good result, a bad one, a risk: only for these |
| `--info` | emphasis that is no verdict |
| `--ok-zone`, `--ok-line`, `--ok-ink`, and the same for `error`, `warn`, `muted`, `info` | the pale fill, its outline, and words in that hue |
| `--font-mono` | code and values; other text needs no font |

- **Coloured words use the `-ink` tokens:** the plain hues are too pale for small text.
- **Colour is never the only sign:** a verdict also has ✓ or ✗, or a word.

## Text does not wrap

Work out the room before you place a line: a character is about 0.55 of the font size wide, 0.62 in bold or mono. A line in a box keeps 14 units free on each side; a longer one gets a wider box or a second line, as a `<tspan>` with its own `x` and `dy="18"` inside the same `<text>`. A heading stands 22 units above the line below it.

## A shape that draws a number carries it

The check compares the drawing with the number, so write the number on the shape:

| The shape | Write |
|---|---|
| bars on one scale, starting from zero | `data-value="620"` on each `<rect>` |
| a limit across them | `data-value="500"` on its `<line>` |
| a share of a whole | `data-value="350" data-of="500"` on the fill, over a track that starts with it |
| a slice of a pie, or a ring | `data-value="72" data-of="100"` on a `<circle>` with `stroke-dasharray`; each further slice has a `stroke-dashoffset` of minus the lengths before it |
| cells that count | `data-value="9" data-of="12"` on the `<g>`, `data-on=""` on each cell that counts |

## Arrows are listed

- **From the edge of one box to the edge of the next,** with the head as `marker-end`, ending 3 units short. Boxes that an arrow joins stand 24 units or more apart, and an arrow goes around a box, never through it.
- **A comment lists every arrow** as the example does: `<!-- edges: a.R → b.L | b.B → c.T -->`, with the side it leaves and the side it enters (`L`, `R`, `T`, `B`). A box is named by its `data-name`. The check uses the list to find an arrow drawn the wrong way round.
