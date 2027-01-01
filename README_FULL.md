# explain-skills, in full

**This file is the reference for the seven skills:** what each one asks for and ships, every check that was run and what it showed, the credits and the tests. The short introduction, with the five principles and the table of the skills, is [README.md](README.md).

The seven are for a text that a person reads alone and has to trust. Five work on the words: one writes the text so that it is easy to skim, one cleans its sentences, two keep it true to its sources, and one tests it on a reader with no context.

Two show it: one draws a figure for a claim whose structure is the point, and one renders the text as a page.

Each skill owns one thing and leaves the rest alone, so they can run one after another on the same text, and each also works without the others.

Two commands own no part of the text. `explain-well` runs them in this order: `keep-sources`, `skimmable-writing`, `deslop-prose`, `draw-figures`, `render-page`, and then asks whether you want a `check-sources` read, a `cold-read`, or both. `show-well` is the same command with the figures and the page always made.

Three more are for slides: `slide-writing` and `render-presentation` make slides and a presentation from a text that is already checked, and the command `present-well` runs `explain-well` and then those two.

## Install

```
/plugin install explain --marketplace ydmitry/explain-skills
```

Or in two steps, from a shell:

```
claude plugin marketplace add ydmitry/explain-skills
claude plugin install explain@explain-skills
```

Or with the [`skills`](https://skills.sh) CLI, which copies the skills in without the plugin:

```
npx skills add ydmitry/explain-skills
```

Installed this way the skills have no `explain:` prefix: `/cold-read`, `/explain-well`. `npx skills add ydmitry/explain-skills --list` shows all twelve, and `--skill <name>` installs one.

The skills are then `/explain:skimmable-writing`, `/explain:deslop-prose`, `/explain:keep-sources`, `/explain:check-sources`, `/explain:cold-read`, `/explain:draw-figures` and `/explain:render-page`. Claude also picks one up by itself when a request fits its description. `/explain:explain-well` runs them all in order, and only you can call it. `/explain:show-well` does the same and always ends with the page. `/explain:slide-writing` and `/explain:render-presentation` are for slides, and `/explain:present-well` runs the whole chain to a presentation.

To use one without the plugin, copy its folder from `skills/` into `~/.claude/skills/`. **The scripts need Python 3 and nothing else.** Three of them, in `draw-figures`, `render-page` and `render-presentation`, also measure in a headless browser when the `playwright` package is installed, and say so when it is not.

## skimmable-writing

**The test is that the text is easy to skim with the eyes.** A reader who looks only at the headings, the bold text and the first sentence of each paragraph gets the story, and can tell which part to stop and read.

The skill asks for:

- the answer first, then one idea in each section of at most 300 words, under a heading that says what is inside;
- an argument as a short paragraph, steps as a numbered list, the same facts over several cases as a table;
- paragraphs of at most 60 words that open with their point, and one thing in bold in each section;
- plain words in place of a name made up during the work, a number with what it covers, a claim with the check that showed it, a fact from a file or a page with a pointer to it;
- for a hand-over: a dated status line, a short summary, and what was ruled out, what is not known and who does what next.

It ships `scripts/skim_check.py`. The check prints what a skimming eye sees and lists what breaks the rules above. It also notes, as a count and not a problem, when three or more headings open with the same word.

**The numbers are house style, not findings.** A script needs something to count, so the rules say 60 words, 300 words and one thing in bold. Published studies support the direction and test none of these numbers.

In one study, students recalled underlined sentences better when only those were underlined; with half of the other sentences underlined as well, recall was no better than with no underlining ([Lorch, Lorch and Klusewitz 1995](https://scholars.uky.edu/en/publications/effects-of-typographical-cues-on-reading-and-recall-of-text/), read as the abstract).

Until 2026-11-26 this skill was named `skimmable-markdown`.

## deslop-prose

**Slop is a sentence that signals instead of saying.** The skill lists fourteen tells, from "it's not just X, it's Y" to "I hope this helps", and says what to do with each.

A reference file gives, for each tell, a case where the same turn of phrase stays. It also says what to compare by eye after the rewrite: a lost "not", "only if" or "may".

The pass rewords sentences and nothing else. Headings, lists, tables, bold and code stay as they are, every number, code name and link is kept, and none is added.

It ships `scripts/prose_check.py`:

- `scan` lists the lines that hold a known tell. It is a finder, not a grade.
- `check` compares the file with a copy from before the pass and exits 0 only when the limits above held.

## keep-sources

**A fact is saved when it is met, not recalled when it is written.** In a long chat the context gets summarised, and the page a number came from is no longer in front of the model.

One folder holds the record: a row for each fact, with the quoted words, the file and lines they stand on, and the fact in plain words. A page, a command's output or a message is saved as a snapshot first, and quoted from the copy.

It ships `scripts/sources.py`. `add` refuses a quote that is not in its source word for word, and a number in the plain-words reading that the quote does not hold. `check` looks every quote up again.

**A screenshot is saved the same way,** for what cannot be quoted: a chart at a moment, a greyed-out button, an error dialog. `snap --image` refuses one that does not say what it shows, where it was taken and when.

A snapshot can hold private data. The folder is working material and is not meant to be committed or published.

## check-sources

**The writer's own check passes what the writer believes.** So a fresh subagent that did not write the text reads it against the sources and reports two kinds of statement: contradicted, and no source.

It ships `scripts/check_sources.py`:

- `brief` writes the reader's instructions: where the text and the sources are, the kept rows, and the numbers and dates of the text that stand in no source.
- `shown` looks up every quote the text shows its reader, in quotation marks or a quoted block, and lists the ones no source holds letter for letter. It needs no reader. It also lists a picture in the text that was not saved as a source.
- `quotes` looks the reader's copied words up. A contradiction counts only when its words are really in the text and in a source, and the command exits 0 when none counts, 2 when one that the reply names could not be read.

A counted contradiction blocks. A statement with no source does not: the writer adds the source, marks the statement as a reading, or cuts it.

## cold-read

**"Can you understand this?" is a question a patient reader always passes.** So a fresh subagent reads it, in the role of the least-informed person the text is for. A model cannot forget what it knows, so it reads like an expert from outside: where it gets stuck a person will too, and a pass proves little.

The author's report to you says so in a line of its own.

The reader first writes down what point the first screen gives. Then it reads the whole text and says its one point in two sentences, where it found it, and what it had to guess.

The read blocks on four things: the point is missed, the first screen does not hold it, a word of the point had to be guessed, or a text written for a decision names no next step. Everything else the reader lists is a minor gap.

It has no script. A review asks whether the text is right; this asks whether a reader without the chat gets its point.

## draw-figures

**A figure is for a claim whose structure is the point.** A line `Figure:` with one sentence marks the figure in the text. The two readers read that sentence with the rest, and on the page it stands above the figure.

The skill says which claims get a figure: there must be a second state to contrast, and the claim must have parts that stand in some relation. **It does not say how to draw.** A fresh agent on the model you work on gets the sentence, the text and a plain request, and never sees the skill. It looks at the picture of its drawing once more and mends it, and the skill then checks the file and puts it in place.

**On Haiku the figures are clearly better than without the skill, because the agent thinks longer.** On Haiku the skill starts it with the effort `xhigh`. On Sonnet and Opus it leaves the effort alone, and the figures are about as good as the ones you get by asking the same model without the skill; there the skill adds the choice of claims, the check and the placing. Opus picked one of two unnamed drawings four times: with two different questions, and with the sides swapped. The sentences are ones that no version was tuned on, and a sentence counts for the side that got three of the four picks:

| The model that works and draws | Skill to no skill | A figure costs, with and without |
|---|---|---|
| Haiku, with longer thinking | 23 to 1 of 25, 1 undecided | $0.02 and under $0.01 |
| Sonnet | 10 to 8 of 25, 7 undecided | $0.15 and $0.10 |
| Opus | 9 to 2 of 14, 3 undecided | $0.66 and $0.29 |

- **The rows of Sonnet and Opus do not show that the skill draws better.** Sonnet's lead is small enough to be chance. On Opus the lead came from one of the two questions; the other was a tie, 5 to 5.
- **Haiku does not reach Opus.** With longer thinking its figure got 6 of 56 picks against one that Opus drew.
- **Longer thinking did not hold on Sonnet:** ahead on 17 practice sentences, level on 14 others (30 of 56 picks), at twice the price.
- **Rules on how to draw did not help.** One person picked the figures of v1.4.8 5 times and those without the skill 17 times, blind. A shorter set of rules, never released, made the figures worse too (4 to 23 on Haiku, 2 to 28 on Sonnet), and no later set led on both models with both questions. A kit of ready-made parts, ten layouts with examples and a second pass over the finished figure did not beat longer thinking alone either.
- **A stronger model does draw better, and costs more.** Opus drawing for Sonnet won 10 to 1 of 14 sentences at $0.34 a figure. It is not the default: ask for it ("let Opus draw the figures") when a figure is worth that.
- **No person judged the figures of the table.** One of the two questions holds one person's reasons from earlier choices. And Opus, who judged, also drew its own row, so it may lean to its own hand there.

A figure is one SVG file on a light ground, so it reads the same on a light and a dark screen. A figure that names no colour and reads the tokens of `assets/tokens.css` turns dark with the page.

It ships `scripts/figures.py`:

- `look` draws one file as a reader will see it and lists its faults: labels that collide, colours that are defined nowhere, more than 90 words. The agent that draws uses it.
- `check` stops at anything that keeps the file from standing alone. It warns about a number that the text lacks, and lists code and names that the text lacks. With `playwright` it also measures: labels that collide, a box that leaves the canvas, an arrow that lands on nothing.
- `preview` writes a picture of each figure. `place` gives each file its sentence, its size and ids of its own, and writes an image line into the text.

## render-page

**The page is the text, shown: the same words in the same order, made by a script.** To change the page you change the text and render again.

`scripts/render.py` turns the Markdown into one HTML file that carries its figures and pictures inside it and asks the network for nothing. What it cannot show it refuses with the line: raw HTML, a `mermaid` block, a picture from the web.

The page adds a list of its sections and two switches. One follows a light or a dark screen. The other dims everything but headings, bold text and first sentences, which is the skim view of `skimmable-writing` on the page itself.

**A text with many links stays readable.** Links take the colour of the text with a soft underline, so a paragraph with several of them does not turn blue. A line that is mostly links, such as a list of sources, becomes a row of chips that a thumb can hit, and a bare web address keeps to one line.

**Code is shown as a card with hints.** You write plain Markdown: the path on a line above the block, and below it a numbered list whose items each open with a piece of the code. The page puts the path at the head, numbers the lines, and sets each hint in a bubble right under its line, with the tip on the piece of code it is about. It skims like the text: the piece a hint is about and the hint's first sentence are dark, and the rest of the code steps back. Only the lines in the list have the colours of their language, so a colour says where to look; an item that is the piece alone colours its line and draws no bubble. A hint that fits no line stops the page. `references/code.md` has a form for each question a reader asks of code: how it works, what changed, which way is better, what a command printed, how a call gets through the files, what a test proves.

`scripts/page_check.py` confirms that the page is the render of the text as it is now and that its words are the text's words. With `playwright` it also confirms that nothing is wider than a phone's screen.

## explain-well

**One command that runs the seven skills in order on a text someone will rely on.** It holds the order, when a step is skipped and when to stop, and it repeats no rule of the other skills.

**Links, quotes, screenshots and figures go in without being asked.** Each section holds one idea, so `scripts/evidence.py` counts what backs each one and warns of a section that states a number with no link or no quote, and of a text of two sections or more with no figure. In 10 sessions on Sonnet over five tasks it took texts from 1.4 quotes to 6.5, from 12 links to 24 and from 1 text in 10 with a figure to 10 in 10, with as many facts kept.

The text's quotes are looked up in its sources by script. The report then gives the path, the text's point in a sentence or two, one line that counts its links, quotes, screenshots and figures, and next steps when there are any. It ends by asking whether you want the text compared with its sources by `check-sources`, read cold by `cold-read`, or both: neither reader runs by default. A line in your `CLAUDE.md` answers it once for every run, for example "explain-well: always run the source check, never the cold read". Claude never starts it on its own: you call it as `/explain:explain-well`.

It is not measured.

## show-well

**`explain-well` that always ends with a page.** It looks for the claims worth a figure, draws them, renders the text as a page and opens it. You call it as `/explain:show-well`, with what to show.

Its subject is the one thing you point at: "show me that" means the last message, not the whole session.

It is not measured.

## slide-writing

**Slides made from a text that is already checked: one claim a slide, and no word or number the text lacks.** A slide has a title that states its claim, a body of a few lines or one figure, and a takeaway that works for a reader who sees only that slide.

The slides are one Markdown file, with a `## ` heading for each slide. `slide_check.py` lists a slide with no takeaway, with too many words, or with a word or number the text does not hold. The skill also marks the few key slides, about four, that tell the story alone.

**Each slide continues the one before it.** The titles are written first and read as one text: each takes up a thing the slide before showed, by its name, and says one new thing. The key slides are checked as a series of their own, since a chat shows them and no other. The check warns where the title of a key slide takes up no word of the key slide before it, and where a title opens with a word such as "It" or "Also".

## render-presentation

**One HTML presentation from the file of slides, and pictures of the slides you name.** The page is one file that asks the network for nothing; a slide fills the screen, whatever its proportion.

`--png key` saves the key slides as PNG pictures, 1366 by 1000 at twice the size, for a chat such as Slack, which shows a picture and no page. `--png 2,5,7` saves the slides with those numbers. `presentation_check.py` measures that every slide fits its screen. It reads Markdown with `render-page`'s script, so the two are installed side by side.

## present-well

**`explain-well`, then slides from its text.** The text is written, checked and read first, because a slide adds no fact of its own. Then `slide-writing`, `draw-figures` and `render-presentation` run, and it ends with the presentation and the pictures of the key slides. You call it as `/explain:present-well`.

## What was measured

**Three checks ran on the skills as they are, on 2026-11-25. `keep-sources` and the main claim are not measured.** The texts are write-ups of four synthetic working sessions of about 3,300 words each. Claude Haiku wrote them, and a second model read them with no other context.

| Claim | What was seen | Measured on |
|---|---|---|
| `skimmable-writing` leaves fewer made-up names that a cold reader cannot say | 0.55 names a write-up against 1.48 with no skill, 40 write-ups each. It gets there by using fewer names, 2.1 against 4.5. | the skill as it is |
| The `check-sources` reader finds false sentences planted in a text | 52 of 60 named, and no false call on those texts. 21 came back as contradicted, 31 as no source. | the skill's own brief, with the text inline and a reader without tools |
| One reply of that reader lists everything | No. It lists a handful. With five false sentences planted in a text it dropped most of what it had reported before, and the count of reported statements rose by 1.75 where the bar asked for 1.78. | the same |
| `deslop-prose` beats a one-line instruction | Not shown: there was no room. Told in one sentence to remove filler, Claude Haiku removed 7.85 of 8 planted sentences and broke no limit, so the comparison was not run. | planted whole sentences only |

## Checks that need no human reader

**Ten checks on 2026-11-26 and 2026-11-27 show no gain from `skimmable-writing` over no skill.** They ran on 80 saved write-ups of the same four sessions: 40 made with no skill, and 40 made with the skill as it stood on 2026-11-25.

A model judge counts as proven only after it moved the right way on damage that a script had planted.

| Question | What was seen | Grader |
|---|---|---|
| Does the skill keep one idea a section better? | No room: with no skill only 5 of 20 write-ups had a section flagged, and the bar for room was 7. | a model judge, proven |
| Does a model prefer the skill's write-up? | No: of 14 pairs it picked each side 3 times and gave no pick 8 times. It picked the text shown first in 27 of 40 calls. | a model asked in both orders, proven |
| Does the skill put key points nearer the top? | Not decided, and no gain: the first 300 words of headings, bold text and first sentences state 4.20 of 12 key points with the skill and 4.75 without, on 20 write-ups each. The gap is about the size of chance and comes from one session. | a model judge, proven at the third try |
| Does the `cold-read` reader see planted damage? | Not shown, for any of three conditions. | the skill's reader on Claude Haiku, with the text inline |
| Does that reader block fewer write-ups made with the skill? | No gap shown: it blocked 19 of 20 made with the skill and 18 of 20 made without. | the same reader, not proven |

## What two counts by script found

**No write-up links to its sources, and pages written with the set open most headings with the same word.** A count describes and is not a grade.

| Question | What was seen |
|---|---|
| Does a text point to its sources? | None of the 80 write-ups holds a link. A text written with the whole set, from a record of 71 sourced facts, pointed to none of them. |
| Do the headings open with the same word? | On six of seven pages written with the set, 43% to 71% of them do. In the 80 write-ups the share is 15% with no skill and 18% with it. |
| Do the sections look less alike with the skill? | Not shown. |

Two things were changed on 2026-11-27 after these counts. `skimmable-writing` now asks for a pointer to the source of a fact, and `skim_check.py` notes headings that open with the same word. No writer has been tested with the note.

## The pointer rule, tried on a writer

**With the rule, 15 of 20 write-ups point to a line of a file that their session shows, against 5 of 20 without it.** Claude Haiku wrote both sets on 2026-11-27 from the same four sessions. The two skill texts are the skill before and after commit `cf5d538`, which added the rule and a paragraph on the heading note.

A script looked each pointer up in the transcript the write-up was written from. Of the 83 pointers made with the rule it could not place 2, and both are right on reading. Where a transcript showed no line of any file, the writers made none up.

The writer had a transcript and no files. It also does not show that the line a pointer names says what the sentence says.

## The pointer rule, on a writer that opens files

**With the rule, 18 of 20 write-ups point to a line that exists, against 0 of 20 without it, and none of 142 pointers leads nowhere.**

On 2026-11-27 Claude Haiku got a folder with one script and its tests, tools to read them, and a request for a hand-over that named no pointer. Four folders, five write-ups each, with the two skill texts of the check above.

A script looked each pointer up in the folder: the file is there and has that line. Without the rule no write-up named a line, and both sets named bare file names about as often, 181 and 183 times. The write-ups are as long in both sets.

The limits: one model, and files of 83 to 352 lines. A rough count found a number or a code word of the sentence on the lines named for 63 of the 142 pointers, and that is not a reading of whether a line says what its sentence says.

## A pointer is trusted whether or not it is right

**The pointer rule is safe only together with `check-sources`.** In a study of 303 people who asked a chatbot their own questions, answers with citations were trusted more than answers without, and the abstract says this held even when the citations were random ([Ding et al. 2025](https://arxiv.org/abs/2501.01303)).

Few readers open a pointer. In one month of English Wikipedia logs, 0.29% of page views included a click on a reference ([Piccardi, Redi, Colavizza and West 2020](https://arxiv.org/abs/2001.08614), read as the abstract). So a text with pointers looks checked to a reader who checks nothing, and a second reader has to look the pointers up before the text is shown.

## The `cold-read` reader, run the way the skill runs it

**Run as a session on Claude Sonnet that opens the file, the reader blocked 7 of 12 write-ups on each of two reads.** On Claude Haiku with the text inline it had blocked 12 of 12. Three runs on 2026-11-27 read 12 write-ups made with no skill, and each run's bars were written first.

| Bar | One reader | Two readers |
|---|---|---|
| Two reads agree on block or pass for at least 10 of 12 write-ups | 8 of 12, not met | 10 of 12, met |
| At most 9 of 12 blocked on each read | 7 and 7, met | 8 and 6, met |
| "The first screen does not hold the point" rises on copies with the opening summary moved to the end | +0.05 against a bar of 0.42, not met | +0.10 against a bar of 0.34, not met |

A guessed word, which had blocked 11 of 12 write-ups on Claude Haiku, was listed in 1 of 24 reads.

The skill asks its reader to read the first screen before the rest. All 34 sessions of the one-reader run opened the whole document at once, so from that day the skill gave the first screen a reader of its own. The two columns are one round each, and no bar was set for the difference between them.

**Since 2026-12-02 one reader does it all again.** On 46 reads its line about the first screen found the point missing about as often as a reader given only those lines: 12 against 12 of 12 where they held nothing of the document, 6 against 6 of 10 with the summary at the end, 14 against 13 of 24 untouched.

## What the runs on that reader do not show

**That the reader sees a first screen without the point is not shown.** In three of the ten copies the next section moved up and stated the same point, so the damage was too weak to tell.

The limits: one model as reader and judge, 12 write-ups of four synthetic sessions, and a `claude -p` session with the tool `Read` standing in for a subagent. No write-up here is known to deserve a pass, so nothing shows that a block is right.

## What was not measured, or only on earlier forms

**Whether a person finds the text easier to skim was never measured.** The form rules come from one person reading write-ups side by side.

| Claim | What was seen | Measured on |
|---|---|---|
| Claude runs the form check when it can | In 12 of 12 runs; listed problems went from 7.9 to 0. | the same script, an older skill text |
| A count of statements with no source is stable | No: two readings of one text differed as much as planted sentences moved it. This is why "no source" does not block. | an earlier prompt |
| `keep-sources` | Not measured here. | |
| `render-page`: code with hints | On seven tasks about real code, two sessions each, all 35 blocks of source code of five lines or more had hints or were a diff, a command or a pair, against none of 5 on the version before. 263 of 269 numbered lines were letter for letter the lines the label named. A model reader called 1 of 103 hints false and could not settle 10. On a phone every hint stood on one screen with its line, against 10 of 32 before. No person was timed. | Sonnet writes, Opus reads, 2026-12-26 |
| `draw-figures`: the figures against those with no skill | Better on Haiku, where the agent thinks longer: 23 to 1 of 25 sentences. About level on Sonnet: 10 to 8 of 25. | Opus judges, 2026-12-28 |
| `draw-figures`: which claims get a figure; the rest of `render-page` | Not measured. Their scripts have tests, and each was tried once by its author on one text. | |
| `slide-writing`: each slide continues the one before | On eight texts, three decks each, a model reader called 14 of 73 boundaries between key slides a new start, against 27 of 72 before the rule, and picked the new key slides in 41 of 48 blind pairs. 12 of 187 titles said something the text does not, against 8 of 171. The wording without the warning: 22 of 71 new starts, 4 of 196 such titles. No person read a card. | Haiku writes, Sonnet reads, 2026-11-30 |
| `slide-writing`, `render-presentation`, `present-well` | Not compared with no skill. On eight tasks a small model finished 14 of 16 runs with every check clean; the failing task passed 3 of 3 after one line was added. Nothing shows that the slides help an audience. | Haiku, 2026-11-29 |

A model reader cannot judge whether a text is pleasant to read. Treat the form rules as one person's taste, written down.

## Credits

**`deslop-prose` adapts published text, and the table lists published work that was read for comparison on 2026-11-21 and 2026-11-22.**

- The tells in `deslop-prose` follow Wikipedia's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) and the [humanizer](https://github.com/blader/humanizer) skill (MIT), reworded and cut down to sentences. Its formatting rules are left out on purpose: here the structure belongs to the writer.

| Work | Bears on | What it is |
|---|---|---|
| [plain-writing-skill](https://github.com/docwriter-org/plain-writing-skill) | `skimmable-writing` | 25 word and sentence rules with an eval harness |
| [docs-writing](https://github.com/mblode/agent-skills) by mblode, since retired | `skimmable-writing` | 51 rules for technical docs: the bottom line first, one idea a section |
| Microsoft, [Scannable content](https://learn.microsoft.com/en-us/style-guide/scannable-content) | `skimmable-writing` | a style-guide page for human writers |
| NN/g, [Concise, Scannable, and Objective](https://www.nngroup.com/articles/concise-scannable-and-objective-how-to-write-for-the-web/) (1997) | `skimmable-writing` | a reader study of scannable web text |
| [lucid-lint](https://github.com/bastien-gallay/lucid-lint) | its check script | a linter of paragraph and sentence length |
| Suhail Mohebi, [handoff packets](https://suhailmohebi.com/notes/handoff-packets/) | the hand-over rules | a hand-over template with evidence and open questions |
| [Handoff Debt](https://arxiv.org/html/2606.02875) | the hand-over rules | a paper that measures a successor agent given notes or the raw record |
| [review-report](https://github.com/Hiveteq/review-report) | `cold-read` | a diff walkthrough with a fresh reader pass |
| [cold-read-gate](https://www.claudepluginhub.com/skills/laurigates-agent-patterns-plugin-agent-patterns-plugin-2/cold-read-gate) | `cold-read` | a fresh reader that states what a draft asks |
| [Hermes Grounded Citations](https://hermes-agent.nousresearch.com/docs/user-guide/skills/bundled/research/research-grounded-citations) | `keep-sources` | a ledger script that rejects a quote not in the page |
| [citefact](https://github.com/hearthresearch/citefact) | `check-sources` | a checker of verbatim quotes against the cited source |
| [anti-slop-writing](https://github.com/adewale/anti-slop-writing) | `deslop-prose` | a style skill with pre-registered evals |

## Where the figures and the page come from

**`draw-figures` and `render-page` come out of `illustrate`, a skill of the same author that is not public.** It began as an adaptation of [visual-explainer](https://github.com/nicobailon/visual-explainer) by Nico Bailon (MIT), which in turn credits [Anthropic's frontend-design skill](https://github.com/anthropics/skills) and [interface-design](https://github.com/Dammyjay93/interface-design) for ideas.

The drawing rules and the checks here were written after that start, and the page layout was written new. Of the 2,434 lines of the two skills, 3 stand word for word in visual-explainer 0.7.1, and all three are one-line CSS idioms. The count takes lines of 30 characters or more.

## Tests

```
cd tests && python3 -m unittest discover -s .
```

**A change to a skill comes with a new version.** Claude Code keeps an installed plugin on its copy until `version` in `.claude-plugin/plugin.json` changes. So `test_plugin_version.py` fails when a file under `skills/` changed and the version did not.

## License

MIT
