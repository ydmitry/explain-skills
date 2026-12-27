---
name: draw-figures
description: Use while writing a text that states a claim whose structure is the point (a before and after, steps in order, parts of a whole, two things on one scale, a flow between a few parts), when a text holds a `Figure:` line that is not drawn yet, or when asked to draw, diagram, illustrate or visualise something a text says.
---

# draw-figures

A figure is for a claim whose structure is the point: a before and an after, a threshold, a part of a whole, a flow. The reader sees the shape before reading a word of it. Where structure adds nothing, a sentence or a table says it better.

**The text owns every fact.** A figure is marked in the text by a line that states its claim, and that line is read with the rest of the text. Every number, name and fact in the drawing stands in the text; the plain words that explain them may be the figure's own.

## Which claims get a figure

Go through the text claim by claim. **A claim gets a figure only when both tests hold:**

- **Contrast:** you can name the state the claim asserts and a concretely different state it rules out: the before, the failure, the other option. With no second state there is nothing to draw.
- **Structure:** with every label deleted, the drawing would still argue the claim. When only the labels would carry it, write a table or a list.

Results and limits are easy to pass over: a row of a results table can hide a gap or a split, and a stated limit is often a threshold.

**When many claims pass, draw the few the text's point rests on.** A table of results whose rows all pass stays a table: one figure for the row the text leads with says more than six alike.

**A definition of a term gets no figure,** even when a picture of it comes to mind. It says what a word means and asserts nothing about the subject, so it fails the contrast test. The same holds for a list of terms and for a sentence on who owns or keeps something.

A mark that already stands in the text and fails a test is not drawn. Say so in your report: its claim stays a sentence, and the mark comes out of the text.

## What a figure holds

**A figure explains its claim: someone who sees only the figure and its sentence understands what happens and why.** It holds, in this order of weight:

1. **The outcome the claim asserts,** marked so that the eye lands there first: the strongest colour, and a short label with the reason or the effect.
2. **The state it is compared with,** drawn the same way, so that the difference is the only thing that changes.
3. **The parts the claim speaks of,** each under the name the text gives it, with one short line that says what happens there or what makes it different.
4. **The real thing where the text has one:** the line of code, the value, the file name, in place of a box that only names it.

**A figure is taken in at a look: about 40 words, in lines of a few words each, across the full width of the text.** Boxes with only names in them leave the explaining to the reader. A second case, a further detail or a side effect that the sentence does not speak of hides the claim, so it stays in the text, however good it is.

One figure carries one claim: three claims are three figures.

## The form a reader expects

**Where readers know a form for a kind of claim, use it.** They can read it before reading a word:

| The claim is about | Form |
|---|---|
| a before and an after, or two versions | the two states side by side or one above the other, drawn alike |
| steps in order | boxes from left to right, or numbered |
| steps that pass between several parts | swimlanes: a lane for each part, time from left to right |
| dates, and a span between them | a line of time |
| one share of a whole | a filled track |
| a whole split into a few parts | a pie, each slice with its number |
| amounts on one scale, or a limit | bars from zero, the limit as a line across them |
| something kept out, or a boundary | zones with a wall between them |
| code that behaves differently | the lines of code, with the span or the line that matters marked |

For any other claim, draw what fits it. Rows and columns of values are a table, never a figure.

An arrow is drawn only for a sequence, a cause or a movement: a reader takes it to mean that something acts or flows. **A sequence shows where it starts and reads one way,** so an arrow that bends around a box to come back needs a label that says when.

## The mark

Where the figure goes, write one line as a paragraph of its own:

```
Figure: Before the guard 60% of the runs were covered, after it 95%.
```

- **The line states the claim,** in a sentence or two. "Figure: coverage chart" names the medium and says nothing.
- **It is the caption and the figure's accessible name,** word for word, without Markdown's backticks and stars. `marks` prints it that way.
- **Write the marks while you write the text,** before `check-sources` and `cold-read` read it. They then read each caption as part of the text.

## Draw what is marked

`FIGS` is `python3 ${CLAUDE_SKILL_DIR}/scripts/figures.py`, and `TEXT` is the Markdown file.

**If you are your tool's small, fast model and it can start a subagent on the next model up, that subagent draws,** however few the figures are: in Claude Code, Haiku hands to Sonnet. Follow `references/figure-agent.md` in place of these steps. A larger model draws itself.

1. **`FIGS marks TEXT`** lists the marks and the file each one gets: `figures/<name of the text>/fig-1.svg` beside the text, numbered in the order of the marks.
2. **Read `references/figure-file.md`,** once, before the first `<svg>`: the shape of the file, the colour tokens, and how a number and an arrow are written so that the check can test them.
3. **Draw each figure as its own file.** It holds what "What a figure holds" lists.
4. **`FIGS check TEXT`** until its last line starts with `OK`. Fix a line that starts `WARN` too, or say why it stays. `references/findings.md` has the fix for each finding.
5. **`FIGS preview TEXT`** writes a picture of each figure, for a light and a dark screen, and prints where: a temporary folder, or the one given with `--out`. Look at each one once: does it explain the claim to someone who has not read the text?
6. **`FIGS place TEXT`** finishes the files and writes an image line above each mark.

## Where the labels come from

**A number, a name or a piece of code is copied from the text, never made up.** The check stops at a number that the text lacks, and lists the words that it lacks so that you can read them once: a plain word that explains is fine, a new name or a new fact is not.

If the figure needs a fact the text lacks, the text is missing it: add it there, where a reader will read it.

## The file

- **One file for one figure:** `fig-N.svg`, for the Nth mark of the text.
- **It names no colour.** Fills and strokes read tokens such as `var(--ok)` and `var(--text)`, so the figure follows a light and a dark screen. `place` writes the palette into the file.
- **Its `aria-label` is the mark's sentence.** When you change the mark, change the label with it; the check compares the two.
- **A mark that draws a number carries it:** `data-value="620"` on a bar, with `data-of` for a share of a whole. The check then compares the drawing with its numbers.
- **Its ids and its style rules start with its own id,** so several figures can stand inline in one page.

`place` leaves a file that shows correctly wherever a browser draws it: on GitHub, in an editor's preview, in a page. Where an image is needed, as in a chat message or an issue tracker, use the pictures that `preview` writes. They are saved at twice the drawn size, so a figure 720 wide is a picture about 1440 pixels wide: where the place lets you set a width, as GitHub does with `<img width="720">`, give the drawn one.

**On a phone a page scrolls a figure wider than about 400 sideways.** For a text that is mainly read there, draw 400 wide with the parts stacked.

## What a clean check does not show

A last line that starts with `OK` means each mark has a figure with its sentence as the label, no colour is typed, no label holds a number the text lacks, every mark that carries its number is drawn in proportion to it, and nothing measured collides or leaves the canvas.

**It does not show that the figure explains its claim, or that its own words are true.** Only the look at the picture in step 5 does.

Without the `playwright` package the check measures nothing and says so. Then say in your report that the geometry was not measured.

## A graph in a text that stays Markdown

**A graph of boxes and arrows can go into the text as a `mermaid` block,** when the text will be read as Markdown and speed matters more than looks. GitHub and most editors draw it. It needs no mark, no file and no check.

Boxes and arrows fit a flow or a sequence. For a comparison or a quantity they are the wrong form: mark a figure, or write a table.

Keep it under about fifteen nodes, take every label from the text, and set no colours. `render-page` refuses such a block: a page shows drawn figures only.

## With the other skills

**This skill owns the figures: which claims get one, and the drawing.** The words stay with the text: `skimmable-writing` owns its structure, the two readers read the marks with it, and `render-page` puts the figures into a page. Each works without the others.
