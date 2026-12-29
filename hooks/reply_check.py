#!/usr/bin/env python3
"""Check that a chat reply is easy to skim.

  python3 reply_check.py FILE     one line for each problem, then a last line that starts OK or FIX (- reads stdin)
  python3 reply_check.py --hook   as a Stop hook of Claude Code: reads the event on stdin and, when the reply has a
                                  problem, sends it back once with what to fix

A reply is checked for four things a skimming eye trips on: a paragraph or a list item over 60 words, a reply over
120 words with nothing in bold and no heading, a reply over 300 words with no heading, and a result given as
name=value in place of a sentence. Code, tables and quotes are not prose and are not counted.
"""
import json
import re
import sys

MAX_PARA = 60       # words in one paragraph or list item
BOLD_FROM = 120     # words of prose from which something has to stand out
SECTIONS_FROM = 300  # words of prose from which the reply needs headings
PAIR = re.compile(r"(?<![\w/?&=.-])[A-Za-z_][\w-]*=\d[\w.%]*")


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def opened(line: str, was):
    """The line that opened the code block a text is in after `line`, false outside one; `was` is the same before it. A block
    closes only at a bare fence of its own sign, as long as its first or longer, less than four spaces further in: four
    backticks can show three."""
    run, top = (re.match(r"(\s*)(```+(?=[^`]*$)|~~~+)(.*)", x.expandtabs(4)) for x in (line, was or ""))
    if not run or not top:
        return line if run else was
    return "" if run[2].startswith(top[2]) and not run[3].strip() and len(run[1]) < len(top[1]) + 4 else was


def prose(text: str) -> list:
    """The paragraphs and list items of a reply, each as one string. Code blocks, tables and quotes are left out."""
    blocks, cur, fenced = [], [], False
    for line in text.split("\n") + [""]:
        if opened(line, fenced) != fenced:
            fenced = opened(line, fenced)
            line = ""
        item = re.match(r"\s*(?:[-*+]|\d+[.)])\s+", line)
        if fenced or not line.strip() or line.lstrip().startswith(("|", ">", "#")) or item:
            if cur:
                blocks.append(" ".join(cur))
            cur = [line[item.end():]] if item and not fenced else []
        else:
            cur.append(line.strip())
    return [b for b in blocks if b.strip()]


def problems(text: str) -> list:
    """(kind, what to do) for each problem of a reply."""
    found, blocks = [], prose(text)
    words = sum(len(b.split()) for b in blocks)
    heads = any(re.match(r"#{1,6} ", line) for line in text.split("\n"))
    for b in blocks:
        n = len(b.split())
        if n > MAX_PARA:
            found.append(("long-paragraph", f'{n} words (over {MAX_PARA}) starting "{b[:40]}": split it, or make its parallel '
                          "parts a list"))
    if words > SECTIONS_FROM and not heads:
        found.append(("no-sections", f"{words} words and no heading: give each idea a section with a heading that says what is in it"))
    elif words > BOLD_FROM and not heads and not re.search(r"\*\*.+?\*\*", " ".join(blocks)):
        found.append(("nothing-stands-out", f"{words} words and nothing in bold: mark the one thing that matters most"))
    plain = " ".join(re.sub(r"`[^`]*`|https?://\S+", " ", b) for b in blocks)
    pairs = sorted(set(PAIR.findall(plain)))
    if pairs:
        found.append(("name-value", f"{', '.join(pairs[:4])}: say the result in a sentence (\"the check found no errors\")"))
    return found


def hook() -> int:
    """A Stop hook: a reply with a problem is sent back once. Anything unexpected lets the turn end."""
    try:
        event = json.loads(sys.stdin.read())
        reply = event.get("last_assistant_message") or ""
        again = bool(event.get("stop_hook_active"))
    except (ValueError, AttributeError):
        return 0
    found = [] if again or not isinstance(reply, str) else problems(reply)
    if found:
        listed = "; ".join(f"{kind}: {what}" for kind, what in found)
        print(json.dumps({"decision": "block", "reason": "Your reply is hard to skim. Write the whole reply again, with the same "
                          f"facts, and fix: {listed}. Do not mention this check."}))
    return 0


def main() -> int:
    if "--hook" in sys.argv:
        return hook()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    text = sys.stdin.read() if not args or args[0] == "-" else open(args[0]).read()
    found = problems(text)
    for kind, what in found:
        print(f"PROBLEM {kind}: {what}")
    words = sum(len(b.split()) for b in prose(text))
    print(f"{'FIX: ' + plural(len(found), 'problem') if found else 'OK: nothing to fix'}. Checked: a reply of {plural(words, 'word')}.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
