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
2. **Draw each figure as one SVG file** that gets its mark's claim across to a reader. How it looks is yours: the picture, the layout, the colours, and how much it says. **Show before you say:** a part of the claim that people know a picture for is drawn as that picture (a clock for a time that changes, a gate for what is kept out, a queue for what waits), and the words say what the picture cannot.
3. **`FIGS check TEXT`** until its last line starts with `OK`. Each finding says what is wrong. Fix a line that starts `WARN` too, or say why it stays.
4. **`FIGS preview TEXT`** writes a picture of each figure and prints where. Look at each one once: does it get the claim across, and is everything on it true?
5. **`FIGS place TEXT`** finishes the files and writes an image line above each mark.

## What is fixed

**Three things hold for every figure, however it looks:**

- **Its facts come from the text.** Every number, name and piece of code on it is copied from there; the words that explain them may be your own. The check stops at a number that the text lacks. A number worked out from the text's numbers says how on its label: `<text data-from="17 October minus 2 May">168 days</text>`. If the figure needs a fact the text lacks, add it to the text first.
- **It is one file that stands alone,** with a `viewBox` 720 wide or less and labels of 12 units or more: no script, `foreignObject`, animation, `@` rule in its styles, or link to another file.
- **It is drawn for a light ground.** `place` puts a white card behind it, so it also reads on a dark screen.

`place` writes the rest: the mark's sentence as the accessible name, the size, and ids that no other figure of the page shares. When you change a mark, run `place` again.

**Draw 720 wide, for a page too.** On a phone a page shrinks such a figure and scrolls it sideways, which is fine. Only when the request says that the text is read on phones, draw 400 wide.

Where an image file is needed, as in a chat message or an issue tracker, use the pictures that `preview` writes. They are saved at twice the drawn size, so give the drawn width where the place lets you set one, as GitHub does with `<img width="720">`.

## What a clean check does not show

A last line that starts with `OK` means that each mark has a figure, no label holds a number the text lacks, nothing measured collides or leaves the canvas, and a shape that carries its number (`data-value`) is drawn in proportion to it.

**It does not show that the figure gets its claim across, or that its own words are true.** Only the look at the picture does.

Without the `playwright` package the check measures nothing and says so. Then say in your report that the geometry was not measured.

## A graph in a text that stays Markdown

**A graph of boxes and arrows can go into the text as a `mermaid` block,** when the text will be read as Markdown and speed matters more than looks. GitHub and most editors draw it. It needs no mark, no file and no check.

Boxes and arrows fit a flow or a sequence. For a comparison or a quantity they are the wrong form: mark a figure, or write a table.

Keep it under about fifteen nodes, take every label from the text, and set no colours. `render-page` refuses such a block: a page shows drawn figures only.

## With the other skills

**This skill owns the figures: which claims get one, and the drawing.** The words stay with the text: `skimmable-writing` owns its structure, the two readers read the marks with it, and `render-page` puts the figures into a page. Each works without the others.
