# explain-skills

**Claude Code skills for a text that a person reads alone and has to trust:** a report, findings, a README, a hand-over. They hold the text to five principles. There are seven skills and two commands that run them, and [one line installs them](#install).

The principles are one reader's taste, written down. What was measured, and what was not, is in [README_FULL.md](README_FULL.md).

## Five principles

**Each principle is a rule in one of the skills,** and each has a figure here, drawn with `draw-figures`.

### One idea in each section

**A section that makes two points is two sections.** A reader decides heading by heading what to read, and a heading can name only one idea.

![One section that holds two ideas becomes two sections, with one idea each and a heading of its own.](figures/README/fig-1.svg)

Figure: One section that holds two ideas becomes two sections, with one idea each and a heading of its own.

### The surface tells the story

**A skimming eye takes in three things: the headings, the bold text and the first sentence of each paragraph.** From these it decides what to read in full, so they have to carry the story.

![Of a page, a skimming eye takes in each heading, each first sentence and the bold text, and passes over the rest.](figures/README/fig-2.svg)

Figure: Of a page, a skimming eye takes in each heading, each first sentence and the bold text, and passes over the rest.

### The page is not monotone

**A page that is all one form gives the eye no place to land.** A paragraph, a table and a list each look different, so on a page with mixed forms the eye finds its way.

![A page that is all one form gives the eye no place to land, and a page with mixed forms has places to land.](figures/README/fig-3.svg)

Figure: A page that is all one form gives the eye no place to land, and a page with mixed forms has places to land.

### No name made up in the chat

**A name made up during the work stays in the chat.** The reader was not there when a fee got the name "the trap", so the text says in plain words what it is.

![A reader stops at "the trap", a name made up in the chat, and reads on where the text has plain words: "the fee for leaving early".](figures/README/fig-4.svg)

Figure: A reader stops at "the trap", a name made up in the chat, and reads on where the text has plain words: "the fee for leaving early".

### A claim shows its proof

**A reader trusts what they can check, so a claim comes with its proof:** a link to the place, the source's own words as a quote, or a screenshot of what a screen showed.

In the figure the claim "Notice is 30 days." comes with a link to the place, "contract, clause 9", and with the contract's own words: "thirty days' written notice".

![A claim alone asks the reader to take the writer's word, and a claim with its proof shows a link, a quote and a screenshot.](figures/README/fig-5.svg)

Figure: A claim alone asks the reader to take the writer's word, and a claim with its proof shows a link, a quote and a screenshot.

## The skills

**Each skill owns one thing and leaves the rest alone,** so they run one after another on the same text, and each also works without the others.

| When | Skill | What it does |
|---|---|---|
| While the work runs | `keep-sources` | saves each fact in a folder, with the words that carry it and where they stand |
| Writing | `skimmable-writing` | the structure: small sections, the point first, one thing in bold |
| After writing | `deslop-prose` | the sentences: removes what signals without saying, such as stock words and staged openers; adds nothing |
| Before showing | `check-sources` | a second reader, a fresh subagent, reports what the sources contradict |
| Before showing | `cold-read` | a fresh subagent with no context says the point and what stopped it |
| After the readers | `draw-figures` | has the next stronger model draw each figure the text marks with a `Figure:` line, checks it and puts it in place |
| Last, for a page | `render-page` | turns the text into one HTML page that says what the text says |

Two commands run them in order: `/explain:explain-well`, and `/explain:show-well`, which always ends with the figures and a page. You call either with what to write up or show, for example `/explain:show-well what we found about the retries`.

**Three more turn a checked text into slides.** `slide-writing` makes the slides, one claim each, with every word and number taken from the text. `render-presentation` makes one HTML presentation from them and saves the key slides as pictures for a chat such as Slack. The command `/explain:present-well` runs the whole chain.

## Replies in the chat

**The plugin also ships an output style that makes every chat reply easy to skim.** In Claude Code, turn it on with `/output-style` and pick `explain:Skimmable`. No hook runs.

[README_REPLIES.md](README_REPLIES.md) has the rest: what the style asks for, where it loads, how to use its rules in other tools, and the check that is included and off.

## Install

```
/plugin install explain --marketplace ydmitry/explain-skills
```

The plugin's name is `explain`, so a skill is called as `/explain:cold-read`. Claude also picks one up by itself when a request fits its description.

Or with the [`skills`](https://skills.sh) CLI, which copies the skills in without the plugin, so a skill is then called as `/cold-read`:

```
npx skills add ydmitry/explain-skills
```

**The scripts need Python 3 and nothing else.** Installing from a shell, or one skill without the plugin, is described in [README_FULL.md](README_FULL.md#install).

## More

**[README_FULL.md](README_FULL.md) has the rest:** what each skill asks for and ships, every check that was run and what it showed, the credits, and how to run the tests.

MIT licence.
