---
name: show-well
description: Runs explain-well to its end with the page always made - the text is written and checked, its figures are drawn, and it is shown as one HTML page. Called by the user only.
argument-hint: "[what to show, or the file to finish]"
disable-model-invocation: true
---

# show-well

One command for something to be shown as a page with figures. What was asked for: $ARGUMENTS

**This is `explain-well` with the figures and the page never left out.** Read `${CLAUDE_SKILL_DIR}/../explain-well/SKILL.md` to the end and follow it: its order, where to start, what to do after the read, when the cold read is asked for, what to skip. Only what differs is here.

## What to show

**The subject is the thing the user points at, and nothing wider.** "This", "that" or "your last message" means that one message or file, not the whole session around it. When the words fit two subjects, ask once before writing.

## What differs from explain-well

| Step | In `explain-well` | Here |
|---|---|---|
| 2 | `draw-figures` marks the claims it says to draw, and at least one in a text of two sections or more | The same, and a short text gets one too: the claim its point rests on |
| 2 | Code is shown in the forms of `render-page`'s `references/code.md` | The same. **Code with hints is the usual one:** a block of source code has its hints, and so does a diff, one for each change whose reason the lines do not show |
| 5 | Runs when the text has a `Figure:` line | The same, and a line that `draw-figures` says not to draw is removed, not left undrawn |
| 6 | Only when a page is asked for | Always. A `WARN` line of `page_check.py` is fixed |

**A short text still gets its page.** Under about 300 words write it with `skimmable-writing` alone, as `explain-well` says, then run steps 5 and 6.

## Showing it

1. Open the page for the user: in the browser on their machine, and sent as a file when they follow from another device.
2. Report after it as `explain-well` says. The first line is the page's whole path, and the path of the text under it. When no figure was drawn, say so.
