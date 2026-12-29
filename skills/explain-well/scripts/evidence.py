#!/usr/bin/env python3
"""What backs each section of a text: python3 evidence.py TEXT

A section holds one idea, so each one is counted on its own. The text is cut at its `## ` headings: a `### ` part
belongs to its section, and what stands before the first `## ` is the opening. For each section:

  Links     what a reader can follow to a source: a Markdown link, a web address, a path with a line (`a.py:12`)
  Quotes    a source's own words: four words or more in double quotation marks, or a block of `>` lines
  Figures   `Figure:` lines
  Pictures  pictures shown that are not a placed figure, such as screenshots

Code blocks are not read. Then one line for each warning; a warning never fails:

  no-link    a section of 40 words or more that states a number and has no link
  no-quote   a section of 40 words or more that states a number or has a link, and has no quote
  no-figure  a text of two sections or more (two ideas or more) with no `Figure:` line

The opening is counted and not warned: it holds the status and the summary, and so does a first section that is
only a list. A section with no number and no link (a plan, open questions) is not warned either. The last line
starts with OK. Exit 0.
"""
import re
import sys
from pathlib import Path

SECTION = 40    # a section of this many words or more is warned when it has no link or no quote
WIDTH = 40      # the width of the heading column

MARK = re.compile(r"Figure:\s+\S")
IMAGE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)[^)]*\)")
LINK = re.compile(r"(?<!!)\[([^\]]+)\]\(\s*<?[^)\s>]+[^)]*\)")
URL = re.compile(r"<?https?://[^\s)>\]]+>?")
SPAN = re.compile(r"`([^`]+)`")
LINED = re.compile(r"[\w./-]+\.\w+(?::\d+|#L\d+)")
QUOTE = re.compile(r'(?<!\w)"([^"]{8,600})"(?!\w)')
WORD = re.compile(r"[^\W_]+")
ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
NUMBER = re.compile(r"\d")


def opened(line: str, was):
    """The line that opened the code block a text is in after `line`, false outside one; `was` is the same before it. A block
    closes only at a bare fence of its own sign, as long as its first or longer, less than four spaces further in: four
    backticks can show three."""
    run, top = (re.match(r"(\s*)(```+(?=[^`]*$)|~~~+)(.*)", x.expandtabs(4)) for x in (line, was or ""))
    if not run or not top:
        return line if run else was
    return "" if run[2].startswith(top[2]) and not run[3].strip() and len(run[1]) < len(top[1]) + 4 else was


def sections(text: str) -> list:
    """(heading, lines outside code blocks) for the opening and each `## ` section."""
    out, fenced = [["", []]], False
    for line in text.splitlines():
        if opened(line, fenced) != fenced:
            fenced = opened(line, fenced)
            continue
        if fenced:
            continue
        if line.startswith("## "):
            out.append([line[3:].strip().strip("#").strip(), []])
        else:
            out[-1][1].append(line)
    return out


def quotes(lines: list) -> int:
    n, block = 0, []
    for line in lines + [""]:
        if line.lstrip().startswith(">"):
            block.append(line.lstrip()[1:])
            continue
        if block:
            n += len(" ".join(block).split()) >= 4
            block = []
        n += sum(len(m.group(1).split()) >= 4 for m in QUOTE.finditer(SPAN.sub(" ", line)))
    return n


def count(lines: list) -> dict:
    links = figures = pictures = words = numbers = 0
    for line in lines:
        if MARK.match(line):
            figures += 1
            continue
        pictures += sum(not re.search(r"fig-\d+\.svg$", m.group(1)) for m in IMAGE.finditer(line))
        rest = IMAGE.sub(" ", line)
        links += len(LINK.findall(rest))
        rest = LINK.sub(r"\1", rest)
        links += len(URL.findall(rest)) + sum(bool(LINED.fullmatch(s.strip())) for s in SPAN.findall(rest))
        prose = URL.sub(" ", re.sub(r"^\s*#+\s", "", rest))
        words += len(WORD.findall(prose))
        numbers += bool(NUMBER.search(re.sub(r"^\s*\d+[.)]\s", "", SPAN.sub(" ", prose))))
    filled = [l for l in lines if l.strip()]
    only_list = bool(filled) and all(ITEM.match(l) or l.startswith((" ", "\t")) for l in filled)
    return {"words": words, "links": links, "quotes": quotes(lines), "figures": figures, "pictures": pictures,
            "numbers": numbers, "only_list": only_list}


def plural(n: int, one: str) -> str:
    return f"{n:,} {one if n == 1 else one + 's'}"


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print(__doc__)
        return 2
    parts = [(head, count(lines)) for head, lines in sections(Path(sys.argv[1]).read_text(errors="replace"))]
    if not parts[0][1]["words"] and not any(parts[0][1][k] for k in ("links", "quotes", "figures", "pictures")):
        parts = parts[1:]
    print(f"{'Section':{WIDTH}}  Words  Links  Quotes  Figures  Pictures")
    for head, c in parts:
        name = head or "(opening)"
        name = name if len(name) <= WIDTH else name[:WIDTH - 1] + "…"
        print(f"{name:{WIDTH}}  {c['words']:>5}  {c['links']:>5}  {c['quotes']:>6}  {c['figures']:>7}  {c['pictures']:>8}")
    warnings = []
    for k, (head, c) in enumerate(parts):
        summary = k == next((i for i, (h, _) in enumerate(parts) if h), None) and c["only_list"]
        if not head or summary or c["words"] < SECTION or not (c["numbers"] or c["links"]):
            continue
        if not c["links"]:
            warnings.append(f'WARN no-link section "{head}": {c["words"]} words and nothing a reader can follow to a source. '
                            "Add a link, or a path with its line, where the section states its fact.")
        if not c["quotes"]:
            warnings.append(f'WARN no-quote section "{head}": {c["words"]} words and none of a source\'s own words. '
                            "Quote the words the section's point rests on, copied letter for letter.")
    total = sum(c["words"] for _, c in parts)
    n = sum(1 for head, _ in parts if head)
    if n >= 2 and not sum(c["figures"] for _, c in parts):
        warnings.append(f"WARN no-figure: {n} sections and no `Figure:` line. Mark the claim the text's point rests on, "
                        "as `draw-figures` says.")
    print("\n".join(warnings), end="\n" if warnings else "")
    sums = {k: sum(c[k] for _, c in parts) for k in ("links", "quotes", "pictures", "figures")}
    print(f"In the text: {plural(sums['links'], 'link')}, {plural(sums['quotes'], 'quote')}, "
          f"{plural(sums['pictures'], 'screenshot')}, {plural(sums['figures'], 'figure')}.")
    warn = f", {plural(len(warnings), 'warning')}" if warnings else ""
    print(f"OK: nothing to fix{warn}. Checked: {plural(n, 'section')}, {plural(total, 'word')}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
