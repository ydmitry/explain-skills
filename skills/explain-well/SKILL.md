---
name: explain-well
description: Runs the explain set, in order, on one text someone will rely on - keep-sources, skimmable-writing, deslop-prose, then draw-figures for the figures the text marks and render-page when a page is asked for. It ends by asking whether a check-sources read and a cold-read are wanted. Called by the user only.
argument-hint: "[what to write, or the file to finish]"
disable-model-invocation: true
---

# explain-well

One command for a text someone will rely on: a report, findings, a write-up, a README. What was asked for: $ARGUMENTS

**This skill owns the order, when a step is skipped and when to stop, and nothing else.** The rules of each step are in that step's skill. Load the skill when you reach its step and follow it. Nothing of it is repeated here.

## Shown without being asked

**The text shows what backs it, whether or not the request asks: links, quotes, code, screenshots and figures.** A request that names them gets no more than this. Write them in at step 2:

| What | Where |
|---|---|
| A link to the source | in each section, beside each fact taken from a file or a page; a table of such facts gets a column of links |
| A quote of the source's own words | in each section, beside the fact its point rests on |
| A screenshot | beside each fact about what the screen of an app showed: a dashboard, a settings page, a dialog. Show each such screenshot the sources hold, even when its words are quoted too. A page, a file or the output of a command is words: it is quoted and linked, and gets no picture. Most texts have none |
| Code | beside each claim about what some lines do, what a change changed, or what a command printed: those lines, in the form that `${CLAUDE_SKILL_DIR}/../render-page/references/code.md` gives for the reader's question. Read it before writing about code. A text about code shows at least one block; a text about anything else shows none |
| A `Figure:` line | for each claim that `draw-figures` says to draw: go through the claims with it. A text of two sections or more has at least one: when no claim passes both of its tests, mark the claim the text's point rests on |

**When the request names screenshots and no fact is about the screen of an app,** the quotes and links stand in their place, and the report says so in one line.

**Each section holds one idea, so each one carries its own backing.** How each is written is in `skimmable-writing` and `draw-figures`.

## The order

| Step | When | Skill | Done when |
|---|---|---|---|
| 1 | While the work runs | `keep-sources` | the last line of `sources.py check` starts with `OK` |
| 2 | Writing | `skimmable-writing`, and `draw-figures` for which claims get a `Figure:` line | the last line of `skim_check.py` starts with `OK` |
| 3 | After writing | `deslop-prose` | the last line of `prose_check.py check` starts with `OK`, and so does that of the check of step 2 |
| 4 | Before showing | the script of `check-sources` that looks the text's quotes up, and no reader | the last line of `check_sources.py shown` starts with `OK` |
| 5 | When the text has a `Figure:` line | `draw-figures` | the last line of `figures.py check` starts with `OK`, and each picture was looked at |
| 6 | Last, only when a page is asked for | `render-page` | the last line of `page_check.py` starts with `OK` |
| 7 | After the report, only for a read the user says yes to | `check-sources` with its reader, `cold-read` | each read asked for is done once, and what it blocks on is fixed |

**One command runs the checks of steps 1 to 3:** `python3 ${CLAUDE_SKILL_DIR}/scripts/explain_check.py TEXT --sources FOLDER`. It prints what each check lists and a last line that starts `OK` or `FIX`. Run it after the sentence pass, fix what it lists, and run it again until that line starts `OK`. Leave `--sources` out when there is no folder.

With `--sources` the command also lists as `WARN no-pointer` each fact that the text states with no link or path to its source: add the one it names, where the fact stands.

**It also counts, for each `## ` section, the links, quotes, figures and pictures in it,** and warns:

- `WARN no-link`: a section that states a number and points at no source. Add the link where the fact stands.
- `WARN no-quote`: a section that states a number or points at a source, and shows none of its words. Quote the words its point rests on.
- `WARN no-figure`: a text of two sections or more with no `Figure:` line. Mark the claim the text's point rests on, and draw it at step 5.

Fix each warning, or leave it when the section has no source to show, such as a plan or an open question.

**No reader is sent before the report.** Step 4 is the script alone: it looks up each quoted passage in the sources, letter for letter, and takes seconds. The two reads by a fresh subagent are the user's choice, asked for at the end.

Steps 5 and 6 add no sentence: a figure's labels come from the text, and the page is the text.

## Where to start

- **Nothing is written yet:** start at step 1, and keep rows from the first fact on.
- **The work is done and no record was kept:** start at step 2, and keep no rows now, not even from files at hand or for a screenshot. Rows written after the work took 1 to 4 minutes of each measured run, more than writing the text. Link each fact to its file instead. A screenshot the text shows is saved with `snap --image` and nothing more: what it shows gets no row. Write what only the chat holds (what the person said, output nobody saved) into one notes file first. In step 4, and in a source read the user asks for, give `check-sources` the files and that notes file with `--source`, the folder of the screenshots with `--sources`, and say in the report that no record was kept.
- **A draft exists:** start at step 2, as a rewrite that keeps every fact.

## When a subagent writes

The writer reads the skill and the sources itself. So **the brief hands both over by path and adds no rule of its own:** it is these lines, filled in, and nothing more.

```
You write one text. The reader: <who they are and what they will do with it>. They were not in this work.
Asked for, in the user's words: <the request, copied>
Read to the end, then follow: <the path of the SKILL.md of each step you hand over>
Show what backs the text as the section "Shown without being asked" of <the path of this SKILL.md> says.
Write from all of these: <the path of every source: the keep-sources folder, the files, the notes. A folder stands for all its files>
Write to: <path>
Reply with the path, the last line the step's check printed, and each kind of fact the sources hold that the text leaves out, with the reason.
```

What only this chat holds goes into a notes file first, and that file is one of the sources. The steps you keep run on the text as it comes back.

## The two reads are asked for, not run

**Before asking, look for an answer the user already gave:** in the request, or in a standing instruction (their `CLAUDE.md` or memory). A read answered there is not asked about, and with both answered the report ends at its next steps.

**Otherwise the report ends with one question: whether the user wants the text compared with its sources, read cold, or both.** The user was in the work and often is the only reader, so they decide what a read is worth here.

| Read | Skill | What it finds | Takes |
|---|---|---|---|
| Against the sources | `check-sources`, with its reader | a number or a claim the sources contradict or do not hold | a minute or two |
| Cold | `cold-read` | what a newcomer cannot follow: a term nobody explained, a point that sits too late | a minute or two |

- **Ask it as the last paragraph of the report,** in one or two sentences that name both reads, what each finds and how long it takes.
- **Only the two reads wait for an answer.** Steps 1 to 6 are done before the report: the quotes are looked up and each marked figure is drawn. The question offers nothing else.
- **On a yes,** run each read asked for, once, both in the same message when both are asked. Fix each counted contradiction and what blocks the cold read. Then run the one command again with `--after-read`: it leaves the comparison of `deslop-prose` out, since a fix for a reader adds what the sentence pass may not. What was made from the text before the fix still says the old thing: correct its figures and slides, then run the steps after step 4 again, each to its `OK`.
- **No second read** unless the user asks. In 23 measured runs a second round of readers took the run from a median of 4.6 minutes to 10.8.
- **The reply after it is one or two sentences for each read:** what it found, and what you changed. It lists no gap you left, no cut you declined and nothing about what a read can or cannot show.
- **Do not ask** about a read that is already answered: by the request, or by a standing instruction of the user (a line in their `CLAUDE.md` or memory such as "explain-well: always run the source check, never the cold read"). A yes runs the read at step 4, before the report, in the same message as the other when both are answered yes. A no skips it. When both are answered, the report has no question.

## What to skip

- **A text under about 300 words, or one nobody will rely on:** this command is too much. Write it with `skimmable-writing` alone.
- **No sources at all,** as for an opinion or a plan from scratch: skip steps 1 and 4, and offer the cold read alone.
- **No tool that starts a subagent:** a read the user asks for is then done by the writer, which is weaker. Say so in the reply.

## The report

The text is a file, so the report does not repeat it. **It is these lines, in this order, and nothing more,** with no line before the first and no label in front of any:

1. **Where it is:** the whole path of the file, or the link of the page, alone on the first line, with no word around it.
2. **What it says:** one or two sentences that give the text's point, as a reader would retell it. Not that a text was written, and not its list of sections.
3. **What backs it, in one line:** the line of the one command that starts `In the text:`, copied. It counts the links, quotes, screenshots and figures.
4. **Next steps, when there are any:** one line, or up to three bullets, each something the user can do or ask for now. Leave the line out when there is none.
5. **The question about the two reads,** as the section above says: only about a read the user has not already answered, and no question at all when both are answered.

**There is no list of what is open, and no other section.** A next step is an action; a gap, a doubt or a thing left undone is not one, and is not reworded into one. What the sources do not say, and what the text could not settle, is in the text, where its reader needs it. The report does not repeat it, as a warning, a note or a next step. How the run went stays out: that its quotes were looked up, a check that was not run again, a record that was not kept, a choice made in a figure.

It is written in the reader's words: it names no skill and no script, and holds no other line a check printed. A step that ran and found nothing to fix goes unsaid.
