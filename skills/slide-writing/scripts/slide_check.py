#!/usr/bin/env python3
"""Check a file of slides: python3 slide_check.py SLIDES [TEXT]

SLIDES is a Markdown file: a `# ` title, then one `## ` heading for each slide. In a slide, a line that
starts `Takeaway:` is its takeaway, `Figure:` marks its figure, `Notes:` is for the speaker and `Key: yes`
marks a key slide. TEXT is the text the slides were made from.

One line per finding. The last line starts with `OK` when there is nothing to fix and with `FIX` and the number of
problems otherwise, then says how many warnings there are and what was checked. Exit 0 when there is no problem.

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
  WARN key-no-link        the title of a key slide takes up no word that the key slide before it showed. A word
                          counts in a longer form too (interrupt, interrupted). Small words, the speaker's notes
                          and, in a file of 5 slides or more, a word that over 6 slides in 10 hold do not count
  WARN pointer-title      a title opens with a word that points at another slide (it, this, also, but)

Without TEXT the two origin checks do not run and the last line says `with no text to compare`.
"""
import re
import sys
from pathlib import Path

MAX_BODY, MAX_TITLE, MAX_TAKEAWAY, MAX_ITEMS, MAX_KEYS = 40, 14, 20, 5, 5
COMMON, COMMON_FROM = 0.6, 5        # a word that over 6 slides in 10 hold is the subject of the whole file: it ties nothing
TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_][^\W_]*")
WORD = re.compile(r"[^\W_]+")
FIELD = re.compile(r"(Takeaway|Figure|Notes|Key(?=:\s*(?i:yes|no|true|false)\s*$)):\s*(.*?)\s*$")     # "Key: P is passed" is no mark
ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s+")
RULE = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")                  # the rule under a table's head
# a line that is no more of the paragraph above it: a quote, a heading, a rule, a picture, a code block
BLOCK = re.compile(r">|#{1,6}\s|\s{0,3}([-*_])(\s*\1){2,}\s*$|\s*!\[.*\]\(\s*(?:<[^<>]*>)?[^)]*\)\s*$|\s*(```[^`]*|~~~.*)$")
# words that carry no fact of their own. A negation, a quantity and a comparison are not among them.
SMALL_WORDS = ("""a an the and or but so of to in on at by for from with as into over under about than then
is are was were be been being am do does did has have had it its this that these those they them their he she
his her we us our you your i me my which who whom whose what when where there here if while""")
# words that tie no slide to another: the small words, and words of number, order, amount and manner
NO_TIE_WORDS = SMALL_WORDS + """ not no nor all every each any some many much more most less least few both either
neither own same other another such only also just very too even still yet again once ever never always often already
now can could will would may might must should shall cannot after before during between through against without
within because until although though whether how why one two three four five six seven eight nine ten first second
third last next new onto upon off out up down per via done having"""
# a title that opens with one of these needs another slide to be read first
POINTERS = """it its this that these those they their them he she his her also but however then later so and or next
instead therefore thus yet still meanwhile afterwards otherwise"""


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


def whole(field, lines: list, i: int) -> str:
    """The text of the field that line i opens, with the lines right under it that are more of it, as present.py takes them;
    those are blanked, so that nobody reads them again."""
    said = field.group(2)
    for j in range(i + 1, len(lines)):
        line, item = lines[j], ITEM.match(lines[j])
        if item and (item.group().strip()[:-1] in ("", "1") or "\n" in said or not said):     # a year that a line break puts first opens no list
            if field.group(1) != "Notes":
                break
            said += "\n" + line[item.end():]
        elif not line.strip() or FIELD.match(line) or BLOCK.match(line) or "|" in line and j + 1 < len(lines) and RULE.match(lines[j + 1]):
            break
        else:
            said += " " + line
        lines[j] = ""
    return said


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
            said = plain(field.group(2) if field.group(1) == "Figure" else whole(field, lines, i))
            cur[{"Takeaway": "takeaways", "Figure": "figures", "Notes": "notes"}[field.group(1)]].append(said)
            cur["said"].append(said)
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


def same_word(a: str, b: str) -> bool:
    """One word, or a word of four letters or more and a form of it up to three letters longer."""
    short, long = sorted((a, b), key=len)
    return a == b or (len(short) >= 4 and long.startswith(short) and len(long) - len(short) <= 3)


def shown(slide: dict) -> set:
    """The words a reader of the slide sees. The speaker's notes are not on a slide."""
    return tokens(" ".join([slide["title"], *slide["body"], *slide["takeaways"], *slide["figures"]]))[0]


def tie(slide: dict, before: dict, no_tie: set, slides: list) -> list:
    """The words of a slide's title that the slide `before` showed, less the words most slides hold."""
    was = shown(before) - no_tie
    held = [shown(s) for s in slides] if len(slides) >= COMMON_FROM else []
    common = lambda w: sum(any(same_word(w, v) for v in h) for h in held) > COMMON * len(slides)
    return [w for w in sorted(tokens(slide["title"])[0] - no_tie) if any(same_word(w, v) for v in was) and not common(w)]


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def result(problems: int, checked: str, warnings: int = 0) -> str:
    """The last line, in words: OK or FIX first, then what was looked at."""
    warn = f", {plural(warnings, 'warning')}" if warnings else ""
    return f"{'FIX: ' + plural(problems, 'problem') if problems else 'OK: nothing to fix'}{warn}. Checked: {checked}."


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
    NO_TIE, POINT = tokens(NO_TIE_WORDS)[0] | {"a", "i"}, set(POINTERS.split())
    problems, warnings = [], []
    last_key = None                                                     # the key slide before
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
        first = WORD.findall(s["title"].lower())[:1]
        if first and first[0] in POINT:
            warnings.append(f"{at} pointer-title \"{s['title']}\" opens with \"{first[0]}\": a reader who sees this slide alone cannot tell what it points at. Name the thing")
        if s["key"] and last_key and not tie(s, last_key, NO_TIE, slides):
            warnings.append(f"{at} key-no-link \"{s['title']}\" takes up nothing that key slide {last_key['n']} showed, and a chat shows the key slides alone. "
                            f"Mark as key a slide that follows from key slide {last_key['n']}, or name in the title a thing that slide showed, if the text ties the two")
        last_key = s if s["key"] else last_key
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
    against = "against the text" if source else "with no text to compare"
    print(result(len(problems), f"{plural(len(slides), 'slide')} ({keys} key), {against}", len(warnings)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
