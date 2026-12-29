#!/usr/bin/env python3
"""Check that a Markdown write-up is easy to skim: python3 skim_check.py FILE [--skim]

Prints one line per problem. The last line starts with `OK` when there is nothing to fix and with `FIX` and the
number of problems otherwise, then says what was checked. Exit 0 when there are none.
A line that starts NOTE is a count and not a problem: it says how many
headings open with the same word, or how long a run of bullets is.
--skim prints what a skimming eye sees: the headings, the bold text, each
paragraph's first sentence and the first sentence of each bullet in a short
list. Read that view alone: it should tell the story.
"""
import re
import sys
from collections import Counter

MAX_PARA = 60      # words in one prose paragraph
MAX_SECTION = 300  # words in one section
MAX_BULLET_RUN = 8 # bullets in a row before the check asks whether they fall into kinds
MAX_BOLD = 0.15    # share of a section's words in bold, labels not counted
SAME_HEAD = 0.4    # share of the headings that open with one word before it is noted
MIN_SAME_HEAD = 3  # and at least this many of them
ABBREV = r"(?i)\b(?:e\.g|i\.e|etc|vs|approx|incl|cf|ca|fig)\.$"


def code_lines(lines: list) -> list:
    """For each line, whether it belongs to a code block, its fences included. A block ends at a fence of the
    same sign that is at least as long as the one it began with, so a longer fence can hold a shorter one."""
    out, fence = [], ""
    for line in lines:
        if fence:
            out.append(True)
            if re.fullmatch(rf"\s*{fence}{fence[0]}*\s*", line):
                fence = ""
        else:
            opens = re.match(r"\s*(```+(?=[^`]*$)|~~~+)", line)
            fence = opens.group(1) if opens else ""
            out.append(bool(opens))
    return out


def split_sections(text: str) -> list:
    """The text cut at its headings. A line that starts with # inside a code fence is not a heading."""
    parts, lines = [[]], text.split("\n")
    for line, code in zip(lines, code_lines(lines)):
        if not code and re.match(r"#{1,6} ", line):
            parts.append([])
        parts[-1].append(line)
    return ["\n".join(p) for p in parts if "".join(p).strip()]


def first_sentence(line: str) -> str:
    """A line up to the end of its first sentence, at most 160 characters.
    A list marker ("1.", "-") and an abbreviation ("e.g.") do not end a sentence."""
    line = line.strip()
    marker = re.match(r"(?:[-*]|\d+\.)\s+", line)
    start = marker.end() if marker else 0
    for m in re.finditer(r"[.!?](?=\s)", line[start:]):
        end = start + m.end()
        if re.search(ABBREV, line[:end]) or line[end:].lstrip()[:1].islower():
            continue
        line = line[:end]
        break
    return line if len(line) < 160 else line[:157] + "..."


def same_opening(headings: list):
    """(how many, of how many, the word) when one first word opens at least MIN_SAME_HEAD headings
    and SAME_HEAD of them all; else None. A leading number is left out: "2. What was found" opens with "What"."""
    firsts = [w[0] for w in ([w for w in re.findall(r"[^\W_]+", h) if not w.isdigit()] for h in headings) if w]
    if not firsts:
        return None
    word, n = Counter(w.lower() for w in firsts).most_common(1)[0]
    if n < MIN_SAME_HEAD or n / len(firsts) < SAME_HEAD:
        return None
    return n, len(firsts), next(w for w in firsts if w.lower() == word)


def outside_code(lines: list) -> list:
    """The lines a reader reads as prose: a code block is looked at, not read, so it is no part of a section's length."""
    return [line for line, code in zip(lines, code_lines(lines)) if not code]


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def result(problems: int, checked: str, warnings: int = 0) -> str:
    """The last line, in words: OK or FIX first, then what was looked at."""
    warn = f", {plural(warnings, 'warning')}" if warnings else ""
    return f"{'FIX: ' + plural(problems, 'problem') if problems else 'OK: nothing to fix'}{warn}. Checked: {checked}."


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    text = open(args[0]).read()
    # a block of settings between two --- lines at the top is not text for a reader
    text = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S)
    sections = split_sections(text)
    problems, notes, skim, total = [], [], [], 0
    same = same_opening([sec.split("\n")[0] for sec in sections if sec.startswith("#")])
    for sec in sections:
        lines = sec.split("\n")
        head = lines[0].strip() if lines[0].startswith("#") else "(before the first heading)"
        body = lines[1:] if lines[0].startswith("#") else lines
        name = head.lstrip("# ")[:50]
        skim.append("\n" + head)
        tokens = " ".join(outside_code(body)).split()
        words = sum(bool(re.search(r"[^\W_]", t)) for t in tokens)  # not the pipes of a table, not the sign of a list item
        total += words
        # the stars of `**kwargs` or `src/**/*.ts` mark nothing: out of the way until a line is shown
        said = [re.sub(r"`[^`]+`", lambda m: m.group(0).replace("*", "\0"), l) for l in outside_code(body)]
        bold = " ".join(re.findall(r"\*\*(.+?)\*\*", " ".join(said)))
        # a label that opens a paragraph or a list item is not emphasis: leave it out of the bold share
        emphasis = " ".join(re.findall(r"\*\*(.+?)\*\*", " ".join(re.sub(r"^\s*(?:[-*]|\d+\.)?\s*\*\*.+?\*\*", "", l) for l in said)))
        if words > MAX_SECTION:
            problems.append(f"{name}: section is {words} words (over {MAX_SECTION}); split it")
        if words > 40 and not bold:
            problems.append(f"{name}: nothing in bold; mark the one thing that matters most here")
        if words > 40 and len(emphasis.split()) / len(tokens) > MAX_BOLD:  # of all that stands there, so one bold row of a table is fine
            problems.append(f"{name}: {100 * len(emphasis.split()) // len(tokens)}% of the section is bold beyond its labels; keep one key point")
        run = []
        for line, code in zip(body + [""], code_lines(body) + [False]):
            if not code and re.match(r"\s*([-*]|\d+\.) ", line):
                run.append(line.strip())
                continue
            if len(run) > MAX_BULLET_RUN:
                notes.append(f"{name}: {len(run)} bullets in a row; if they fall into kinds a reader would look for, group them under labels or use a table")
            else:
                # the eye still reads a short list; of a long one it keeps only the bold words
                for item in run:
                    skim.append("  " + first_sentence(item))
            run = []
            if code or not line.strip() or line.startswith(("|", ">")):
                continue
            n = len(line.split())
            skim.append("  " + first_sentence(line))
            if n > MAX_PARA:
                problems.append(f"{name}: paragraph of {n} words (over {MAX_PARA}) starting \"{line.strip()[:40]}\"")
        for b in (b.replace("\0", "*") for b in re.findall(r"\*\*(.+?)\*\*", " ".join(said))):
            if not any(b in s for s in skim[-len(body) - 1:]):
                skim.append("    bold: " + b)
    if "--skim" in sys.argv:
        print("\n".join(skim))
        print()
    for p in problems:
        print("PROBLEM " + p)
    for n in notes:
        print("NOTE " + n)
    if same:
        print(f'NOTE {same[0]} of {same[1]} headings open with "{same[2]}"; let each open with what its section holds')
    print(result(len(problems), f"{plural(len(sections), 'section')}, {plural(total, 'word')}"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
