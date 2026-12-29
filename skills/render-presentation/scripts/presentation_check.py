#!/usr/bin/env python3
"""Check a presentation against the slides it was made from: python3 presentation_check.py PAGE SLIDES [--figures DIR]

One line per finding. The last line starts with `OK` when there is nothing to fix and with `FIX` and the number of
problems otherwise, then says how many warnings there are, how many words were compared and whether the sizes were
measured. Exit 0 when there is no problem.

  not-the-render  the page is not what present.py makes of the slides now: the page was edited by hand, or
                  the slides or a figure changed after it was made. Run present.py again; never edit the page.
  words-differ    the words a reader sees on the page are not the words of the slides, slide by slide. The
                  numbers of the slides and the two switches are not counted.
  network         the page would ask the network for a file.
  figures         the page does not hold one figure for each mark.
  slide-overflow  (measured) on a screen of 1366 by 1000 or 1280 by 720 a slide holds more than fits it.
  card-cut-off    (measured) a table or a line of code is wider than the picture of its slide in cards/. On the page
                  it scrolls. A warning when the slide is marked key and has no picture yet.
  small-text      (measured) on one of those screens a label of a figure is drawn under 9.5 pixels.
  overflow        (measured) on a phone held upright the page is wider than the screen.
  console         (measured) the page's script reported an error.
  WARN small-text-phone  (measured) on a phone held upright a label of a figure is drawn under 9.5 pixels.
  WARN card-stale        a picture in cards/ is older than the slides or a figure: make the pictures again.

The measured checks need the playwright package; without it they do not run and the output says so.
--no-measure skips them.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import present  # noqa: E402
from present import render  # noqa: E402
import page_check  # noqa: E402  (render-page's: present.py put its folder on the path)

SCREENS = ((1366, 1000), (1280, 720))
PHONE = (390, 844)
MIN_FONT = 9.5

FITS = """() => [...document.querySelectorAll('.slide')].flatMap(s => {
    const inn = s.querySelector('.in'), body = s.querySelector('.body');
    const over = (el) => el && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1);
    return over(inn) || over(body) ? [s.id.replace('slide-', '')] : []; })"""
CUT = """() => [...document.querySelectorAll('.slide')].flatMap(s => {
    const el = [...s.querySelectorAll('.scroll, pre')].find(e => e.scrollWidth > e.clientWidth + 1);
    return el ? [[+s.id.replace('slide-', ''), el.matches('pre'), el.scrollWidth, el.clientWidth]] : []; })"""
SMALL = """(min) => [...document.querySelectorAll('.fig svg')].flatMap(svg => {
    const vb = svg.viewBox.baseVal, r = svg.getBoundingClientRect();
    const scale = vb && vb.width && vb.height ? Math.min(r.width / vb.width, r.height / vb.height) : 1;
    const bad = [...svg.querySelectorAll('text')].map(t => parseFloat(getComputedStyle(t).fontSize) * scale).filter(px => px < min);
    return bad.length ? [svg.id + ': ' + bad.length + ' label(s), the smallest ' + Math.min(...bad).toFixed(1) + 'px'] : []; })"""


def slide_words(path: Path) -> list:
    """The words of the slides as a reader of the page meets them: slide by slide the title, the body, the
    takeaway and the notes. A `Figure:` line and a `Key:` line put no word on the page."""
    lines, skipped = render.strip_front(path.read_text())
    title_at, cover, slides = present.read(lines, skipped)

    def shown(numbered):
        out, fenced = [], False
        for _, line in numbered:
            if re.match(r"\s*(```|~~~)", line):
                fenced = not fenced
            elif not fenced and render.MARK.match(line):
                continue
            out.append(line)
        return out + ["```"] * fenced

    parts = ([lines[title_at]] if title_at is not None else []) + shown(cover)
    for s in slides:
        parts += ["## " + s["title"]] + shown(s["body"]) + [t for _, t in s["takeaways"]] + [t for _, t in s["notes"]]
    return page_check.text_words("\n".join(parts))


def cut_off(n: int, code: bool, wide: int, room: int, made: bool) -> tuple:
    return ("card-cut-off", (f"card-{n}.png cuts off " if made else f"a picture of slide {n} would cut off ") + ("a line of code" if code else "a table")
            + f" on the right: it is {wide} px wide and has room for {room}, and a picture cannot be scrolled. "
            + ("Break or shorten the line" if code else "Take out or shorten a column") + ", or split the slide")


def measure(page_path: Path, cards: set, keys: set):
    """(problems, warnings, why it did not run). `cards` are the slides that have a picture, `keys` those marked key."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, [], f"the playwright package is not importable from {sys.executable}; install it only where your instructions allow"
    found, warned = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for width, height in SCREENS + (PHONE,):
                page = browser.new_page(viewport={"width": width, "height": height})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0]))
                page.goto(page_path.resolve().as_uri())
                page.wait_for_timeout(150)
                small = page.evaluate(SMALL, MIN_FONT)
                if (width, height) == PHONE:
                    wide = page.evaluate("() => document.documentElement.scrollWidth")
                    if wide > width + 1:
                        found.append(("overflow", f"on a phone {width} wide the page is {wide} wide"))
                    warned += [("small-text-phone", f"on a phone {width} wide {s}: draw the figure narrower, or say that the "
                                "presentation is not read on a phone") for s in small]
                else:
                    found += [("slide-overflow", f"slide {n} holds more than fits a screen of {width} by {height}: cut words, "
                               "or split the slide") for n in page.evaluate(FITS)]
                    for n, *cut in page.evaluate(CUT) if (width, height) == present.CARD else []:
                        if n in cards | keys:
                            (found if n in cards else warned).append(cut_off(n, *cut, n in cards))
                    found += [("small-text", f"on a screen of {width} by {height} {s}") for s in small]
                found += [("console", e) for e in errors]
                page.close()
            browser.close()
    except Exception as exc:
        return None, [], f"the browser did not start ({str(exc).splitlines()[0]})"
    return found, warned, ""


def stale_cards(page_path: Path, slides_path: Path, figures: Path) -> list:
    folder = page_path.parent / "cards" / slides_path.stem
    if not folder.is_dir():
        return []
    newest = max([slides_path.stat().st_mtime_ns] + [f.stat().st_mtime_ns for f in figures.glob("fig-*.svg")])
    old = sorted(c.name for c in folder.glob("card-*.png") if c.stat().st_mtime_ns < newest)
    return [("card-stale", f"{', '.join(old)} in {folder} {'is' if len(old) == 1 else 'are'} older than the slides or a "
             "figure: run present.py with --png again")] if old else []


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def result(problems: int, checked: str, warnings: int = 0) -> str:
    """The last line, in words: OK or FIX first, then what was looked at."""
    warn = f", {plural(warnings, 'warning')}" if warnings else ""
    return f"{'FIX: ' + plural(problems, 'problem') if problems else 'OK: nothing to fix'}{warn}. Checked: {checked}."


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page", type=Path)
    ap.add_argument("slides", type=Path)
    ap.add_argument("--figures", type=Path)
    ap.add_argument("--no-measure", action="store_true")
    a = ap.parse_args(argv)
    for f in (a.page, a.slides):
        if not f.is_file():
            print(f"no such file: {f}")
            return 2
    html_text = a.page.read_text()
    problems = []
    fresh, deck, slides = present.present(a.slides, a.figures)
    if fresh is None:
        problems.append(("not-the-render", f"the slides do not render now: {deck.errors[0][1]} (line {deck.errors[0][0]})"))
    elif fresh != html_text:
        problems.append(("not-the-render", "the page is not what present.py makes of the slides now: run it again, and never edit the page"))
    seen = page_check.Seen()
    seen.feed(html_text)
    wanted = slide_words(a.slides)
    if seen.words != wanted:
        problems.append(("words-differ", page_check.first_difference(seen.words, wanted).replace("the text reads", "the slides read")))
    problems += [("network", n) for n in seen.net]
    if re.search(r"@import|url\(\s*[\"']?(?:https?:)?//", html_text):
        problems.append(("network", "a stylesheet asks for a file from the web"))
    if fresh is not None and seen.figures != deck.nfig:
        problems.append(("figures", f"the slides have {deck.nfig} mark(s) and the page holds {seen.figures} figure(s)"))
    warnings = stale_cards(a.page, a.slides, a.figures or a.slides.parent / "figures" / a.slides.stem)
    measured = False
    if not a.no_measure:
        cards = {int(c.stem[5:]) for c in (a.page.parent / "cards" / a.slides.stem).glob("card-*.png") if c.stem[5:].isdigit()}
        found, warned, why = measure(a.page, cards, {n for n, s in enumerate(slides, 1) if s["key"]})
        if found is None:
            print(f"NOTE measured checks did not run: {why}")
        else:
            measured = True
            problems += found
            warnings += warned
    for kind, detail in problems:
        print(f"PROBLEM {kind} {detail}")
    for kind, detail in warnings:
        print(f"WARN {kind} {detail}")
    print(result(len(problems), f"{plural(len(seen.words), 'word')}, sizes {'measured' if measured else 'not measured'}", len(warnings)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
