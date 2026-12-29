#!/usr/bin/env python3
"""Make a presentation from a file of slides: python3 present.py SLIDES [-o PAGE] [--png WHICH] [--figures DIR]

SLIDES is a Markdown file: a `# ` title, then one `## ` heading for each slide. In a slide, `Takeaway:` is
its takeaway, `Figure:` marks its figure (fig-N.svg in figures/<name of the file>/ beside it, or DIR),
`Notes:` is for the speaker and `Key: yes` marks a key slide. A takeaway and notes may run over several lines,
up to a blank one.

The presentation is one HTML file that asks the network for nothing. It says what the slides say: the only
words it adds are each slide's number and two switches.

--png WHICH also saves slides as pictures, into cards/<name of the file>/card-N.png beside the page:
`key` for the slides marked `Key: yes`, `all` for every slide, or numbers such as `2,5,7`. A picture is
1366 by 1000 at twice the size, on a light ground, with no slide number. A picture of a slide with a
figure leaves the takeaway out and prints it as `card-N takeaway: ...`. It needs the playwright package.

Prints the page's path and a line such as `Page written: 9 slides (4 key), 2 figures.`, then how many cards were
made when --png is given. `ERROR line N: ...` lines and a last line that starts with `FIX` (exit 1) when it wrote
no page.
"""
import argparse
import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE_SKILL = HERE.parent.parent / "render-page" / "scripts"
if not (PAGE_SKILL / "render.py").is_file():
    sys.exit(f"render-presentation reads Markdown with render-page's script, and {PAGE_SKILL / 'render.py'} is not there: "
             "install the two skills side by side")
sys.path.insert(0, str(PAGE_SKILL))
import render  # noqa: E402

FIELD = re.compile(r"(Takeaway|Notes|Key(?=:\s*(?i:yes|no|true|false)\s*$)):\s*(.*?)\s*$")     # "Key: P is passed" is no mark
CARD = (1366, 1000)   # the proportion a chat shows a picture in without cutting it; saved at twice this size


class Deck(render.Page):
    """render-page's reader of Markdown, with a figure shown bare: on a slide the title is its caption."""

    def figure(self, raw: str, line: int) -> str:
        made = super().figure(raw, line)
        if not made:
            return ""
        svg = re.search(r'<div class="fig">(.*)</div>', made, re.S).group(1)
        root = render.ROOT.search(svg)
        tag = re.sub(r"\sstyle=(\"[^\"]*\"|'[^']*')", "", root.group(0))
        return f'<div class="fig">{svg[:root.start()] + tag + svg[root.end():]}</div>'


def read(lines: list, skipped: int):
    """(the title's line index or None, the title slide with its body and notes, the slides). A slide: line (in the
    file, from 1), title, body [(line, text)], takeaways [(line, text)], notes, key."""
    title_at, cover, slides, cur, fenced = None, [], [], None, False
    for i, line in enumerate(lines):
        no = skipped + i + 1
        if re.match(r"\s*(```|~~~)", line):
            fenced = not fenced
        elif not fenced:
            head = re.match(r"(#{1,2})\s+(.*?)\s*#*\s*$", line)
            if head and len(head.group(1)) == 1 and title_at is None and cur is None:
                title_at = i
                cur = front = {"body": cover, "notes": []}
                continue
            if head and len(head.group(1)) == 2:
                cur = {"line": no, "title": head.group(2), "body": [], "takeaways": [], "notes": [], "key": False}
                slides.append(cur)
                continue
            field = FIELD.match(line) if cur is not None else None
            if field and not slides and field.group(1) != "Notes":
                field = None                                # the title slide has notes, and no other field
            if field and field.group(1) == "Key":
                cur["key"] = field.group(2).lower() in ("yes", "true")
                continue
            if field:
                cur["takeaways" if field.group(1) == "Takeaway" else "notes"].append((no, whole(field, lines, i)))
                continue
        (cover if cur is None else cur["body"]).append((no, line))
    return title_at, {"body": cover, "notes": []} if title_at is None else front, slides


def whole(field, lines: list, i: int) -> str:
    """The text of the field that line i opens, with the lines right under it that are more of it; those are blanked, so that
    nobody reads them again. A field is a paragraph; notes may hold a list too, and it keeps its lines."""
    said = field.group(2)
    for j in range(i + 1, len(lines)):
        line, item = lines[j], render.ITEM.match(lines[j])
        if item and (item.group(2)[:-1] in ("", "1") or "\n" in said or not said):      # a year that a line break puts first opens no list
            if field.group(1) != "Notes":
                break
            said += "\n" + line
        else:
            table = "|" in line and j + 1 < len(lines) and render.ROW_RULE.match(lines[j + 1])
            if not line.strip() or table or FIELD.match(line) or render.IMAGE.match(line.strip()) or not item and render.Page.starts_block(line):
                break
            said = f"{said} {line.strip()}" if said else line.strip()
        lines[j] = ""
    return said


def blocks(deck: Deck, numbered: list) -> str:
    """HTML for lines that may have gaps in their numbering: each run of neighbours is rendered with its own
    first line number, so an error names the right line of the file."""
    out, run_ = [], []
    for no, line in numbered + [(None, None)]:
        if run_ and (no is None or no != run_[-1][0] + 1):
            out.append(deck.blocks([l for _, l in run_], run_[0][0]))
            run_ = []
        if no is not None:
            run_.append((no, line))
    return "\n".join(o for o in out if o)


def aside(deck: Deck, notes: list) -> str:
    """The HTML of a slide's notes, or nothing."""
    return "".join('<aside class="notes">' + (deck.blocks(t.split("\n"), no, tight=True) if "\n" in t else deck.inline(t, no)) + "</aside>\n"
                   for no, t in notes)


def present(path: Path, figures: Path = None):
    """(the page as a string or None, the Deck with its errors, the slides)."""
    figures = figures or path.parent / "figures" / path.stem
    deck = Deck(path, figures)
    lines, skipped = render.strip_front(path.read_text())
    title_at, cover, slides = read(lines, skipped)
    if title_at is None:
        deck.error(1, "the file has no `# ` title above its first slide")
    if not slides:
        deck.error(1, "the file has no `## ` slide: each slide starts with a `## ` heading")
    out = []
    if title_at is not None:
        head = re.match(r"#\s+(.*?)\s*#*\s*$", lines[title_at]).group(1)
        body = deck.inline(head, skipped + title_at + 1)
        deck.title = html.unescape(re.sub(r"<[^>]+>", "", body))
        under = blocks(deck, cover["body"])
        out.append(f'<section class="slide cover" id="slide-0">\n<div class="in">\n<h1>{body}</h1>\n'
                   + (f'<div class="body">\n{under}\n</div>\n' if under else "") + aside(deck, cover["notes"]) + "</div>\n</section>")
    for n, s in enumerate(slides, 1):
        if len(s["takeaways"]) != 1:
            deck.error(s["line"], f"the slide has {len(s['takeaways']) or 'no'} `Takeaway:` line{'s' if s['takeaways'] else ''}; it needs one")
        body = blocks(deck, s["body"])
        take = "\n".join(f'<p class="takeaway">{deck.inline(t, no)}</p>' for no, t in s["takeaways"])
        out.append(f'<section class="slide{" key" if s["key"] else ""}" id="slide-{n}">\n<div class="in">\n'
                   f'<div class="count" data-chrome style="--at:{n / len(slides):.4f}">{n} / {len(slides)}</div>\n'
                   f'<h2>{deck.inline(s["title"], s["line"])}</h2>\n<div class="body">\n{body}\n</div>\n{take}\n'
                   + aside(deck, s["notes"]) + "</div>\n</section>")
    if deck.errors:
        return None, deck, slides
    page = (HERE.parent / "assets" / "deck.html").read_text()
    for key, value in (("{{title}}", html.escape(deck.title, quote=False)), ("{{tokens}}", render.token_css()), ("{{code}}", render.code_css()), ("{{codejs}}", render.code_js()),
                       ("{{slides}}", "\n".join(out))):
        page = page.replace(key, value, 1)
    return page, deck, slides


def which(spec: str, slides: list):
    """(the numbers of the slides to save, or None and why not)."""
    if spec == "all":
        return list(range(1, len(slides) + 1)), ""
    if spec == "key":
        keys = [n for n, s in enumerate(slides, 1) if s["key"]]
        return (keys, "") if keys else (None, "no slide is marked `Key: yes`: mark the key slides, or give their numbers")
    if not re.fullmatch(r"\s*\d+(\s*,\s*\d+)*\s*", spec):
        return None, f"--png takes `key`, `all` or numbers such as 2,5,7, not `{spec}`"
    numbers = sorted({int(x) for x in spec.split(",")})
    missing = [n for n in numbers if not 1 <= n <= len(slides)]
    if missing:
        return None, f"there is no slide {missing[0]}: the presentation has {len(slides)}"
    return numbers, ""


def cards(page_path: Path, numbers: list, folder: Path):
    """(the pictures written, why none could be)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [], f"the playwright package is not importable from {sys.executable}; install it only where your instructions allow"
    made = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": CARD[0], "height": CARD[1]}, device_scale_factor=2, color_scheme="light")
            page.goto(page_path.resolve().as_uri())
            page.evaluate("() => { document.documentElement.setAttribute('data-card', ''); document.documentElement.setAttribute('data-theme', 'light'); }")
            page.wait_for_timeout(150)
            folder.mkdir(parents=True, exist_ok=True)
            for n in numbers:
                target = folder / f"card-{n}.png"
                page.locator(f"#slide-{n}").screenshot(path=str(target))
                made.append(target)
            browser.close()
    except Exception as exc:
        return made, f"the browser did not start ({str(exc).splitlines()[0]})"
    return made, ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slides", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="the page to write; the file's name with .html by default")
    ap.add_argument("--png", metavar="WHICH", help="also save slides as pictures: key, all, or numbers such as 2,5,7")
    ap.add_argument("--figures", type=Path, help="the figures folder, if not figures/<name of the file>/ beside it")
    a = ap.parse_args(argv)
    if not a.slides.is_file():
        print(f"no such file: {a.slides}")
        return 2
    page, deck, slides = present(a.slides, a.figures)
    numbers, why = which(a.png, slides) if a.png and page is not None else ([], "")
    if page is not None and numbers is None:
        deck.error(1, why)
    if deck.errors:
        for line, what in sorted(deck.errors):
            print(f"ERROR line {line}: {what}")
        print(f"FIX: {render.plural(len(deck.errors), 'problem')}. No page was written.")
        return 1
    target = a.out or a.slides.with_suffix(".html")
    target.write_text(page)
    print(target)
    print(f"Page written: {render.plural(len(slides), 'slide')} ({sum(s['key'] for s in slides)} key), {render.plural(deck.nfig, 'figure')}.")
    if not a.png:
        return 0
    made, why = cards(target, numbers, target.parent / "cards" / a.slides.stem)
    for m in made:
        print(m)
    for m in made:                      # a card with a figure leaves its takeaway out: it goes into the message
        s = slides[int(m.stem.split("-")[1]) - 1]
        if any(text.startswith("Figure:") for _, text in s["body"]):
            print(f"{m.stem} takeaway: {render.plain(s['takeaways'][0][1])}")
    if why:
        print(f"ERROR the pictures were not made: {why}")
    print(f"{len(made)} of {render.plural(len(numbers), 'card')} made.")
    return 0 if len(made) == len(numbers) else 1


if __name__ == "__main__":
    sys.exit(main())
