#!/usr/bin/env python3
"""Check a file of slides: python3 slide_check.py SLIDES [TEXT]

SLIDES is a Markdown file: a `# ` title, then one `## ` heading for each slide. In a slide, a line that
starts `Takeaway:` is its takeaway, `Figure:` marks its figure, `Notes:` is for the speaker and `Key: yes`
marks a key slide. TEXT is the text the slides were made from.

One line per finding, then `slides=N key=K`, `source=yes|no`, `warnings=N` and, last, `problems=N`.
Exit 0 when problems=0.

  no-title, no-slides     the file has no `# ` title, or no `## ` slide
  no-takeaway             a slide has no `Takeaway:` line; two-takeaways: it has more than one
  two-figures             a slide has more than one `Figure:` line
  long-slide              the body of a slide is over 40 words (title, takeaway, notes and code not counted)
  long-title              a slide's title is over 14 words; long-takeaway: its takeaway is over 20
  number-not-in-text      (with TEXT) a number on a slide that the text does not hold
  word-not-in-text        (with TEXT) a word on a slide that the text does not hold. Small words that carry
                          no fact (the, is, they, of, and) are not looked up; no, not, all and every are
  WARN label-title        a title of one or two words names a topic and states no claim
  WARN long-list          a slide lists more than 5 items
  WARN many-key-slides    more than 5 slides are marked as key

Without TEXT the two origin checks do not run and the output says `source=no`.
"""
import re
import sys
from pathlib import Path

MAX_BODY, MAX_TITLE, MAX_TAKEAWAY, MAX_ITEMS, MAX_KEYS = 40, 14, 20, 5, 5
TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_][^\W_]*")
WORD = re.compile(r"[^\W_]+")
FIELD = re.compile(r"(Takeaway|Figure|Notes|Key):\s*(.*?)\s*$")
ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s+")
# words that carry no fact of their own. A negation, a quantity and a comparison are not among them.
SMALL_WORDS = ("""a an the and or but so of to in on at by for from with as into over under about than then
is are was were be been being am do does did has have had it its this that these those they them their he she
his her we us our you your i me my which who whom whose what when where there here if while""")


def plain(md: str) -> str:
    """A line of Markdown as the words a reader sees: no backticks, stars or link targets."""
    md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"`+([^`]*)`+", r"\1", md)
    md = re.sub(r"(\*\*|__)(.+?)\1", r"\2", md)
    return " ".join(md.split())


def tokens(s: str):
    """(words, numbers) of a string. A word is two characters or more and starts with a letter; a plural and
    its singular count as one word. A number loses its thousands commas."""
    words, numbers = set(), set()
    for t in TOKEN.findall(s):
        if t[0].isdigit():
            numbers.add(re.sub(r",(?=\d{3}(?!\d))", "", t))
        elif len(t) > 1:
            w = t.lower()
            words.add(w[:-1] if len(w) > 3 and w.endswith("s") and w.isalpha() else w)
    return words, numbers


def read_slides(text: str):
    """(the title or None, the slides). A slide: n, line, title, body (its lines), items, takeaways, figures,
    notes, key, said (every line a reader or the speaker meets, code left out)."""
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        lines = [""] * (end + 1) + lines[end + 1:] if end else lines
    title, slides, cur, fenced = None, [], None, False
    for i, line in enumerate(lines):
        if re.match(r"\s*(```|~~~)", line):
            fenced = not fenced
            continue
        if fenced:
            continue
        head = re.match(r"(#{1,2})\s+(.*?)\s*#*\s*$", line)
        if head and len(head.group(1)) == 1 and title is None and cur is None:
            title = plain(head.group(2))
            continue
        if head and len(head.group(1)) == 2:
            cur = {"n": len(slides) + 1, "line": i + 1, "title": plain(head.group(2)), "body": [], "items": 0,
                   "takeaways": [], "figures": [], "notes": [], "key": False, "said": [plain(head.group(2))]}
            slides.append(cur)
            continue
        if cur is None or not line.strip():
            continue
        field = FIELD.match(line)
        if field and field.group(1) == "Key":
            cur["key"] = field.group(2).lower() in ("yes", "true")
            continue
        if field:
            cur[{"Takeaway": "takeaways", "Figure": "figures", "Notes": "notes"}[field.group(1)]].append(plain(field.group(2)))
            cur["said"].append(plain(field.group(2)))
            continue
        if re.match(r"\s*!\[.*\]\([^)]*\)\s*$", line) or re.match(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$", line):
            continue                                                    # a picture line, the rule under a table's head
        item = ITEM.match(line)                                         # a marker opens the line; "Windows 11. A" holds none
        cur["items"] += bool(item)
        cur["body"].append(plain(line[item.end():] if item else line))
        cur["said"].append(cur["body"][-1])
    return title, slides


def count(s: str) -> int:
    return len(WORD.findall(s))


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or len(args) > 2 or args[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    paths = [Path(a) for a in args]
    for p in paths:
        if not p.is_file():
            print(f"no such file: {p}")
            return 2
    raw = paths[0].read_text()
    title, slides = read_slides(raw)
    source = tokens(plain(paths[1].read_text())) if len(paths) == 2 else None
    SMALL = tokens(SMALL_WORDS)[0] | {"a", "i"}
    problems, warnings = [], []
    if title is None:
        problems.append("no-title the file needs a `# ` line with the title of the presentation, above the first slide")
    if not slides:
        problems.append("no-slides the file has no `## ` heading: each slide starts with one")
    for s in slides:
        at = f"slide {s['n']}"
        if not s["takeaways"]:
            problems.append(f"{at} no-takeaway \"{s['title']}\" (line {s['line']}): add a line `Takeaway: ...` that works for a reader who sees only this slide")
        elif len(s["takeaways"]) > 1:
            problems.append(f"{at} two-takeaways {len(s['takeaways'])} lines start with `Takeaway:`; a slide has one")
        if len(s["figures"]) > 1:
            problems.append(f"{at} two-figures {len(s['figures'])} `Figure:` lines; one figure a slide, so split the slide")
        body = sum(count(b) for b in s["body"])
        if body > MAX_BODY:
            problems.append(f"{at} long-slide {body} words in the body; {MAX_BODY} at most. Cut it, or split the slide")
        if count(s["title"]) > MAX_TITLE:
            problems.append(f"{at} long-title {count(s['title'])} words; {MAX_TITLE} at most")
        for t in s["takeaways"]:
            if count(t) > MAX_TAKEAWAY:
                problems.append(f"{at} long-takeaway {count(t)} words; {MAX_TAKEAWAY} at most")
        if count(s["title"]) < 3:
            warnings.append(f"{at} label-title \"{s['title']}\" names a topic: write the claim of the slide as its title")
        if s["items"] > MAX_ITEMS:
            warnings.append(f"{at} long-list {s['items']} items; {MAX_ITEMS} read at a look")
        if source:
            words, numbers = tokens(" ".join(s["said"]))
            for n in sorted(numbers - source[1]):
                problems.append(f"{at} number-not-in-text {n}: the text does not hold it. Take the number from the text, or leave it out")
            for w in sorted(words - source[0] - SMALL):
                problems.append(f"{at} word-not-in-text {w}: say it in the words of the text")
    if source and title:
        words, numbers = tokens(title)
        problems += [f"title word-not-in-text {w}: say it in the words of the text" for w in sorted(words - source[0] - SMALL)]
        problems += [f"title number-not-in-text {n}" for n in sorted(numbers - source[1])]
    keys = sum(s["key"] for s in slides)
    if keys > MAX_KEYS:
        warnings.append(f"many-key-slides {keys} slides are marked `Key: yes`; about four is enough for a chat, {MAX_KEYS} at most")
    for p in problems:
        print("PROBLEM " + p)
    for w in warnings:
        print("WARN " + w)
    print(f"slides={len(slides)} key={keys}")
    print(f"source={'yes' if source else 'no'}")
    print(f"warnings={len(warnings)}")
    print(f"problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
