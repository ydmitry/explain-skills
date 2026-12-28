---
name: draw-figures
description: Use while writing a text that states a claim whose structure is the point (a before and after, steps in order, parts of a whole, two things on one scale, a flow between a few parts), when a text holds a `Figure:` line that is not drawn yet, or when asked to draw, diagram, illustrate or visualise something a text says.
---

# draw-figures

**Were you asked to draw one figure into one SVG file, with a request that begins "Use no skill for this"? Then stop reading here** and do what the request says.

A figure explains a claim whose structure is the point: a before and an after, a threshold, a part of a whole, a flow. The reader follows it on the drawing, step by step or side by side, and understands more than the sentence told them. Where structure adds nothing, a sentence or a table says it better.

**A figure is marked in the text by a line that states its claim,** and that line is read with the rest of the text.

## Which claims get a figure

Go through the text claim by claim. **A claim gets a figure only when both tests hold:**

- **Contrast:** you can name the state the claim asserts and a concretely different state it rules out: the before, the failure, the other option. With no second state there is nothing to draw.
- **Structure:** the claim has parts that stand in some relation: before and after, side by side, inside, one leading to the next. When the parts are only a list, write a table or a list.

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

1. **`FIGS marks TEXT`** lists the marks and the file each one gets: `figures/<name of the text>/fig-1.svg` beside the text, numbered in the order of the marks.
2. **For each mark start one fresh agent on your own model,** several at once when there are several, in the foreground (`run_in_background: false`), with the request below and nothing else. When you are Haiku, start it with the effort `xhigh`: longer thinking is what lifts your figures most. Fill in the three names and the claim, and add no advice. It is not told how to draw, on purpose: in the maintainer's comparisons no set of drawing rules reliably did better than a plain request, and most did worse.

   ```text
   Use no skill for this: all you need is in this message. The file <TEXT> holds a text. This is a claim of the text: "<CLAIM>". Draw a figure that gets this claim across to a reader, as one SVG file, <FILE>. When it is drawn, run `python3 <SKILL>/scripts/figures.py look <FILE>`: it lists possible faults, such as labels that overlap, and writes a picture beside the file. Look at the picture the way the reader will see it, mend what is wrong or unclear, and look again. The figure is shown under its text in a column 760 px wide, on a white page. Do not change <TEXT>. When you are done, reply with the path of the figure file.
   ```

   Do not draw it yourself, a single figure either: you have read this skill, and the agent has not. Only with no way to start an agent, do what the request says yourself.

   The agent runs on a stronger model only when the user asks for that.
3. **`FIGS check TEXT`** until its last line starts with `OK`. Mend only what a finding names, in the file, and leave the rest of the drawing as it is. Give the reason for a `WARN` that stays.
4. **`FIGS preview TEXT`** writes a picture of each figure and prints where. Look at each one: is everything on it true to the text? Mend what is false, and nothing else.
5. **`FIGS place TEXT`** finishes the files and writes an image line above each mark.

## What is fixed

**Three things hold for every figure, however it looks:**

- **It states nothing false.** What the text measured, named or wrote stands on it as the text has it; the explaining may be in other words. The check warns about a number that the text lacks. A picked one that only makes the case concrete may stay when nobody can take it for a measurement; else write "example" beside it, or the text's own number.
- **It is one file that stands alone,** with a `viewBox` 760 wide or less and labels of 12 units or more: no script, `foreignObject`, animation, `@` rule in its styles, or link to another file.
- **It is drawn for a light ground.** `place` puts a white card behind it, so it also reads on a dark screen.

`place` writes the rest: the mark's sentence as the accessible name, the size, and ids that no other figure of the page shares. When you change a mark, run `place` again.

**A figure is up to 760 wide, for a page too.** On a phone a page shrinks such a figure and scrolls it sideways, which is fine. Only when the request says that the text is read on phones, put "400 px wide" in place of "760 px wide" into the request.

Where an image file is needed, as in a chat message or an issue tracker, use the pictures that `preview` writes. They are saved at twice the drawn size, so give the drawn width where the place lets you set one, as GitHub does with `<img width="720">`.

## What a clean check does not show

A last line that starts with `OK` means that each mark has a figure, nothing measured collides or leaves the canvas, and a shape that carries its number (`data-value`) is drawn in proportion to it.

**It does not show that the figure gets its claim across, or that its own words are true.** Only the look at the picture does.

Without the `playwright` package the check measures nothing and says so. Then say in your report that the geometry was not measured.

## A graph in a text that stays Markdown

**A graph of boxes and arrows can go into the text as a `mermaid` block,** when the text will be read as Markdown and speed matters more than looks. GitHub and most editors draw it. It needs no mark, no file and no check.

Boxes and arrows fit a flow or a sequence. For a comparison or a quantity they are the wrong form: mark a figure, or write a table.

Keep it under about fifteen nodes, take every label from the text, and set no colours. `render-page` refuses such a block: a page shows drawn figures only.

## With the other skills

**This skill owns the figures: which claims get one, and the drawing.** The words stay with the text: `skimmable-writing` owns its structure, the two readers read the marks with it, and `render-page` puts the figures into a page. Each works without the others.
