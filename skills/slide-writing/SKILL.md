---
name: slide-writing
description: Use when a finished text is to become slides - asked for slides, a deck, a presentation, a talk, or a few cards to post in a chat - or when a file of slides is to be checked or made easier to take in.
---

# slide-writing

A slide is seen for a few seconds, often alone: on a screen while someone talks, or as one picture in a chat. So a slide carries one claim, and it can be read with nobody speaking over it.

**The text owns every fact.** Slides are made from a text that is finished and checked. A slide says less than the text and never more: each word and number on it stands in the text.

## A slide has four parts

| Part | What it is |
|---|---|
| Place | its place in the series. The presentation shows it as a line of progress |
| Title | the claim of the slide, as a sentence |
| Body | one figure, or a few lines, a short list or a small table |
| Takeaway | one line that works for a reader who sees only this slide |

**The title states the claim; it does not name a topic.** "The guard made every check pass", not "Results". A reader who reads only the titles, in order, gets the story.

**The takeaway is what stays** when the slide is posted alone. It says what follows from the slide, and it does not repeat the title word for word.

## Which slides to make

1. **Find the claims the text's point rests on.** Its opening and its headings name most of them. A text of ten sections is often six slides.
2. **One claim a slide.** Two claims are two slides. A claim that needs a paragraph to be said stays in the text.
3. **Put them in the order of the argument:** the main point first, then what shows it, then what it does not show, then the next step.
4. **Leave out what only supports.** How the work went, a definition, a list of terms and a source's path stay in the text. A limit of the result is a claim and gets its slide.

## What goes on a slide

- **Few words:** a body of 40 words at most, a title of 14, a takeaway of 20. What needs more stays in the text.
- **The form follows the content,** as in a text: steps are a numbered list, the same facts over a few cases are a small table, an argument is one or two sentences.
- **A figure where the structure is the point.** `draw-figures` says which claims get one. A slide has at most one, and its other lines are then few.
- **Numbers agree across the slides.** A count, a date or a total is the same on every slide that gives it, and a sum adds up.
- **A verdict is shown by a word or a shape, never by colour alone.** Write "passed" or "failed".

## The file

The slides are one Markdown file, `slides.md` beside the text:

```
# The title of the presentation

## The guard made every check pass

- Before the guard 3 of 8 checks passed
- After it all 8 pass

Takeaway: A bad header no longer registers.
Key: yes
Notes: One run on one machine showed it.

## The next slide's claim
```

| Line | What it does |
|---|---|
| `# ` | the title of the presentation. Lines under it, above the first slide, stand on the title slide |
| `## ` | starts a slide; the heading is its title |
| `Figure: ` | marks the slide's figure with the sentence it shows, as `draw-figures` says. The title is its caption |
| `Takeaway: ` | the slide's takeaway. Every slide has one |
| `Key: yes` | marks a key slide |
| `Notes: ` | a line for the speaker. It is not on the slide |

## The key slides

**Mark the few slides that tell the story alone,** about four: the main point, the result it rests on, its limit, the next step. They are the ones saved as pictures for a chat, where more than a few is too much for a thread.

The user may change the pick before any picture is made. Say in your report which slides you marked.

## Check

`python3 ${CLAUDE_SKILL_DIR}/scripts/slide_check.py slides.md TEXT` until it prints `problems=0`. `TEXT` is the text the slides were made from.

It lists a slide with no takeaway, with two figures or with too many words, and **a word or a number on a slide that the text does not hold.** Small words that carry no fact, such as "the", "is" and "they", are not looked up; "not", "no" and "all" are. For a word it lists, say it in the text's words. If the slide needs it, the text is missing it: add it there first, where it is checked with the rest.

A line that starts `WARN` is a title that names a topic, a list of more than five items, or more than five key slides. Fix it, or say why it stays.

Without `TEXT` the check cannot compare, and prints `source=no`. Say so in your report.

The numbers 40, 14, 20 and five are house style, chosen so that a script can count them. No study tests them.

## What a clean check does not show

`problems=0` shows the form and where the words came from. **It does not show that the slides carry the text's point,** or that the order argues it. Read the titles alone, in order: they should tell the story.

## With the other skills

**This skill owns the slides: which claims get one, and what each says.** The text comes first: `skimmable-writing` writes it, and `check-sources` and `cold-read` read it before any slide is made. `draw-figures` draws a slide's figure, and `render-presentation` makes the presentation and the pictures of the key slides. Each works without the others.
