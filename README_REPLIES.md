# Replies that can be skimmed

**The plugin ships an output style for chat replies, and a check for them that is off.** The style is eight rules that Claude Code adds to every reply. Other tools can use the same rules as pasted instructions.

## What the style asks for

**The reader looks at the first line, the headings and the bold text, and decides from that what to read in full.** The style, [`output-styles/skimmable.md`](output-styles/skimmable.md), writes every reply for that look:

- the answer comes first;
- a paragraph or a list item is 60 words at most;
- a reply over about 120 words has one thing in bold;
- a reply over about 300 words has headings;
- steps are a numbered list, the same facts over several cases are a table;
- a result is a sentence, never `errors=0`;
- a name made up during the work becomes plain words;
- a claim carries its proof: the file and line, the command and what it returned, or a link.

## Turn it on in Claude Code

**Run `/output-style` and pick `explain:Skimmable`.** The name has a capital letter; `explain:skimmable` does not load. To set it without the menu, put `"outputStyle": "explain:Skimmable"` in your settings.

Installing the plugin changes no reply by itself. The style applies only once you pick it.

## Where it loads

**An output style is a Claude Code feature, so the file loads only there.**

| Where | Loads the style |
|---|---|
| Claude Code in the terminal | yes, checked with a live session |
| Claude Code in the IDE extensions and the desktop app | yes, by the docs |
| Agent SDK and non-interactive mode | yes, by the docs |
| Cowork, and Chat on claude.ai | no: plugin styles are ignored there |
| Other coding agents | no: they have no output styles |

The rows marked "by the docs" follow [Output styles](https://code.claude.com/docs/en/output-styles.md) and [Plugin platform support](https://claude.com/docs/plugins/platform-support), read on 2026-12-05. They were not tried.

## Use the rules in another tool

**Copy the eight rules into the place where that tool reads its standing instructions.** The body of the file is plain Markdown with nothing specific to Claude Code:

| Tool | Where the rules go |
|---|---|
| claude.ai | the project's instructions, or your profile preferences |
| Another coding agent | `AGENTS.md`, or the tool's own rules file |
| Claude Code without the plugin | `CLAUDE.md` |

This route is not tested. The test below ran the rules as an output style, which is part of the system prompt. Pasted instructions may bind less firmly.

## The check, which is off

**`hooks/reply_check.py` checks one reply for four things:** a paragraph or list item over 60 words, over 120 words with nothing in bold and no heading, over 300 words with no heading, and a result written as `name=value` outside code.

As a Stop hook it sends a reply with a problem back once, with what to fix. The plugin does not register it, for two reasons: a plugin hook cannot ship off, and a reply that is sent back was already shown, so you see it twice.

To turn it on, copy the script to `~/.claude/hooks/` and add this to `~/.claude/settings.json`:

```json
{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3 ~/.claude/hooks/reply_check.py --hook"}]}]}}
```

You can also run it on a saved reply: `python3 hooks/reply_check.py reply.md`.

## What a test showed

**With the style alone, 29 of 36 replies had nothing to fix, against 18 of 36 plain.** Twelve prompts, Haiku twice and Sonnet once, in Claude Code.

| 36 replies each | Plain | Style alone | Style and check |
|---|---|---|---|
| Nothing to fix | 18 | 29 | 36 |
| A paragraph over 60 words | 11 | 5 | 0 |
| Over 300 words with no heading | 9 | 2 | 0 |
| Words in a reply | 341 | 258 | 248 |
| Replies shown twice | | | 5 |

The check that counts is the same one that sends replies back, and it sees form only: not whether the answer comes first, nor whether it is right.
