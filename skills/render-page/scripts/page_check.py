#!/usr/bin/env python3
"""Check a page against the text it was rendered from: python3 page_check.py PAGE TEXT [--figures DIR]

One line per problem. The last line starts with `OK` when there is nothing to fix and with `FIX` and the number of
problems otherwise, then says how many warnings there are, how many words were compared and whether the sizes were
measured. Exit 0 when there is no problem.

  not-the-render  the page is not what render.py makes of the text now: the page was edited by hand, or
                  the text or a figure changed after it was rendered. Render again; never edit the page.
  words-differ    the words a reader sees on the page are not the words of the text, in order. The bar
                  (the list of sections and the two switches) is not counted. This is read from the page
                  and from the Markdown separately, so it also catches a fault of the renderer. A `#` that
                  ends a word (C#) and each parenthesis count as words; other symbols do not.
  network         the page would ask the network for a file.
  figures         the page does not hold one figure for each mark.
  overflow        (measured) at a width of 320, 360 or 768 the page is wider than the screen.
  small-text      (measured) at a width of 360 a label of a figure is drawn under 9.5 pixels.
  console         (measured) the page's script reported an error.

A warning is no problem and is counted apart: code (a label names other lines than its block shows, hints are not in
the order of their lines, or a block is longer than 40 lines) and figure-cut-off (measured: a figure does not show whole on a phone).

The measured checks need the playwright package; without it they do not run and the output says so.
--no-measure skips them.
"""
import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402

WORD = re.compile(r"[^\W_]+(?:\\?#)*|[()]")    # a word with a `#` that ends it (C#), and each parenthesis
WIDTHS = (320, 360, 768)
PHONE = 390         # the screen a figure is tried on: one that does not show whole there is a warning
MIN_FONT = 9.5
ASKS = re.compile(r"@import|url\(\s*[\"']?(?:https?:)?//")     # in a style block or one of PAINT, never in a text that shows it
PAINT = ("style", "fill", "stroke", "filter", "mask", "clip-path", "cursor", "marker-start", "marker-mid", "marker-end")


def words(s: str) -> list:
    """The words of s; `C\\#` in the text and `C#` on the page are the same word."""
    return [w.replace("\\", "") for w in WORD.findall(s)]


class Seen(HTMLParser):
    """The words a reader sees in the page's text: not the bar, not a script or a style, not inside a figure's drawing."""
    VOID = {"meta", "br", "hr", "img", "link", "input", "path", "rect", "line", "circle", "ellipse", "use", "polyline", "polygon", "stop"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.hidden, self.words, self.figures, self.net = [], 0, [], 0, []
        self.code, self.notes = None, []    # inside a code block: its text, and [number, words] of each hint shown in it

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "svg" and (a.get("id") or "").startswith("fig-"):
            self.figures += 1
        for key in ("src", "href"):
            if tag != "a" and re.match(r"(?:https?:)?//", a.get(key) or ""):
                self.net.append(f"<{tag} {key}={a[key][:60]}>")
        self.net += [f"<{tag} {key}={a[key][:60]}>" for key in PAINT if ASKS.search(a.get(key) or "")]
        if tag in self.VOID:
            return
        if tag == "pre" and self.code is None:
            self.code, self.notes = "", []
        if self.code is not None and a.get("class") == "note":
            self.notes.append([int(a["data-h"]), []])
            tag = "note"
        hide = tag in ("script", "style", "svg", "title", "head") or "data-chrome" in a
        self.stack.append((tag, hide))
        self.hidden += hide

    def handle_startendtag(self, tag, attrs):
        if tag not in self.VOID:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)
        else:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "div" and any(t == "note" for t, _ in self.stack) and [t for t, _ in self.stack if t in ("note", "div")][-1] == "note":
            tag = "note"
        if tag == "pre" and self.code is not None and not self.in_note():
            # the text holds a block and then its hints; the page shows each hint under its line
            self.words += words(self.code) + [w for _, note in sorted(self.notes, key=lambda n: n[0]) for w in note]
            self.code = None
        if all(t != tag for t, _ in self.stack):    # `</rect>` closes nothing that was kept: a browser passes over it too
            return
        while self.stack:
            t, hide = self.stack.pop()
            self.hidden -= hide
            if t == tag:
                break

    def in_note(self) -> bool:
        return any(t == "note" for t, _ in self.stack)

    def handle_data(self, data):
        if self.stack and self.stack[-1][0] == "style" and ASKS.search(data):
            self.net.append("a stylesheet asks for a file from the web")
        if self.hidden:
            return
        if self.code is None:
            self.words += words(data)
        elif self.in_note():
            self.notes[-1][1] += words(data)
        else:
            self.code += data       # joined first: a colour may start in the middle of what counts as one word


# code is matched first and a sign after a backslash next, so that a link shown in code stays as it is written
LINK = re.compile(r"(`+).+?\1|\\[^\w\s]|!?\[(?P<said>(?:[^\[\]]|\[[^\]]*\])+)\]\(\s*<?(?:[^\s()>]|\([^\s()>]*\))+>?(?:\s+\"[^\"]*\")?\s*\)|<mailto:(?P<mail>[^>\s]+)>")


def prose_words(lines: list) -> list:
    """The words of a paragraph's lines, read as one line: code or a link may run over a line end. Of a link only its text is on the page."""
    return words(LINK.sub(lambda m: m["said"] or m["mail"] or m[0], " ".join(lines)))


def text_words(text: str, title=None) -> list:
    """The words of a Markdown text as a reader of the rendered page meets them."""
    lines, _ = render.strip_front(text)
    read = 0                        # up to this line each `&lt;` is the character that the page shows
    out, fence = [], ""             # fence: the marks that opened a code block; as many or more close it
    para = []                       # the lines read so far of the paragraph, item or heading at hand
    if title:
        out += words(title)
    for i, line in enumerate(lines):
        bare = line.lstrip("> ")
        if not bare or bare[0] == "|" or render.Page.starts_block(bare):
            out += prose_words(para)
            para = []
        run = re.match(r"\s*(```+|~~~+)([^`]*)$", line)
        if run and not fence:
            fence = run.group(1)
            continue
        if run and run.group(1).startswith(fence) and not run.group(2).strip():
            fence = ""
            continue
        if fence:
            out += words(line)
            continue
        if re.match(r"\s*!\[.*\]\(\s*(?:<[^<>]*>)?[^)]*\)\s*$", line):          # a picture: its words are not on the page
            continue
        if render.ROW_RULE.match(line) and "-" in line and "|" in line:  # the rule under a table's head
            continue
        if re.match(r"\s{0,3}([-*_])(\s*\1){2,}\s*$", line):
            continue
        if i >= read:               # by paragraph: code, where `&lt;` is only letters, may run over a line end. A sign turns into a comma, which marks nothing
            ends = lambda l: not l or l[0] == "|" or render.Page.starts_block(l)
            read = next((k for k in range(i + 1, len(lines)) if ends(lines[k].lstrip("> "))), len(lines))
            lines[i:read] = render.characters("\n".join(lines[i:read]), lambda c: c if WORD.match(c) or c == "#" else ",").split("\n")
        line = re.sub(r"^Figure:\s+", "", lines[i])
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line)
        line = re.sub(r"^(?:>\s?)+", "", line)
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line)
        line = re.sub(r"^#{1,6}\s+", "", line)
        para.append(line.strip())
    return out + prose_words(para)


def first_difference(page: list, text: list) -> str:
    n = next((i for i, (a, b) in enumerate(zip(page, text)) if a != b), min(len(page), len(text)))
    show = lambda words: " ".join(words[max(0, n - 4):n + 6]) or "(the end)"
    return f'at word {n + 1} the page reads "{show(page)}" and the text reads "{show(text)}"'


def measure(page_path: Path):
    """(problems, warnings, why it did not run)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, [], f"the playwright package is not importable from {sys.executable}; install it only where your instructions allow"
    found, warned = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for width in WIDTHS:
                page = browser.new_page(viewport={"width": width, "height": 900})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0]))
                page.goto(page_path.resolve().as_uri())
                page.wait_for_timeout(150)
                over = page.evaluate("""() => {
                    const w = document.documentElement.clientWidth, out = [];
                    if (document.documentElement.scrollWidth > w + 1) out.push('the page is ' + document.documentElement.scrollWidth + ' wide');
                    for (const el of document.querySelectorAll('main *')) {
                      if (el.closest('.fig, .scroll, pre')) continue;
                      const r = el.getBoundingClientRect();
                      if (r.width && r.right > w + 1) { out.push('<' + el.tagName.toLowerCase() + '> ends at ' + Math.round(r.right)); break; }
                    }
                    return out; }""")
                found += [("overflow", f"at {width} wide: {o}") for o in over]
                if width == 360:
                    small = page.evaluate("""(min) => [...document.querySelectorAll('.fig svg')].flatMap(svg => {
                        const vb = svg.viewBox.baseVal, scale = vb && vb.width ? svg.getBoundingClientRect().width / vb.width : 1;
                        const bad = [...svg.querySelectorAll('text')].map(t => parseFloat(getComputedStyle(t).fontSize) * scale).filter(px => px < min);
                        return bad.length ? [svg.id + ': ' + bad.length + ' label(s), the smallest ' + Math.min(...bad).toFixed(1) + 'px'] : []; })""", MIN_FONT)
                    found += [("small-text", f"at 360 wide {s}") for s in small]
                found += [("console", e) for e in errors]
                page.close()
            page = browser.new_page(viewport={"width": PHONE, "height": 900})
            page.goto(page_path.resolve().as_uri())
            page.wait_for_timeout(150)
            cut = page.evaluate("""() => [...document.querySelectorAll('.fig')].flatMap(f => {
                const svg = f.querySelector('svg');
                if (!svg || f.scrollWidth <= f.clientWidth + 1) return [];
                return [svg.id + ': shown ' + Math.round(svg.getBoundingClientRect().width) + ' px wide in a frame ' + f.clientWidth + ' px wide']; })""")
            warned += [("figure-cut-off", f"{c} on a {PHONE} px screen, so its right part shows when it is scrolled sideways; "
                        "redraw it 400 units wide only for a page that is read on phones") for c in cut]
            page.close()
            browser.close()
    except Exception as exc:
        return None, [], f"the browser did not start ({str(exc).splitlines()[0]})"
    return found, warned, ""


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def result(problems: int, checked: str, warnings: int = 0) -> str:
    """The last line, in words: OK or FIX first, then what was looked at."""
    warn = f", {plural(warnings, 'warning')}" if warnings else ""
    return f"{'FIX: ' + plural(problems, 'problem') if problems else 'OK: nothing to fix'}{warn}. Checked: {checked}."


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page", type=Path)
    ap.add_argument("text", type=Path)
    ap.add_argument("--figures", type=Path)
    ap.add_argument("--title")
    ap.add_argument("--no-measure", action="store_true")
    a = ap.parse_args(argv)
    for f in (a.page, a.text):
        if not f.is_file():
            print(f"no such file: {f}")
            return 2
    html_text = a.page.read_text()
    problems = []
    fresh, made = render.render(a.text, a.figures, a.title)
    if fresh is None:
        problems.append(("not-the-render", f"the text does not render now: {made.errors[0][1]} (line {made.errors[0][0]})"))
    elif fresh != html_text:
        problems.append(("not-the-render", "the page is not what render.py makes of the text now: render again, and never edit the page"))
    seen = Seen()
    seen.feed(html_text)
    wanted = text_words(a.text.read_text(), a.title if made.title == a.title else None)
    if seen.words != wanted:
        problems.append(("words-differ", first_difference(seen.words, wanted)))
    problems += [("network", n) for n in seen.net]
    if fresh is not None and seen.figures != made.nfig:
        problems.append(("figures", f"the text has {made.nfig} mark(s) and the page holds {seen.figures} figure(s)"))
    measured, warnings = False, [("code", f"line {line}: {what}") for line, what in made.warnings]
    notes = []
    if not a.no_measure:
        found, warned, why = measure(a.page)
        warnings += [w for w in warned if w[0] != "figure-cut-off"]
        notes += [w for w in warned if w[0] == "figure-cut-off"]
        if found is None:
            print(f"NOTE measured checks did not run: {why}")
        else:
            measured = True
            problems += found
    for kind, detail in problems:
        print(f"PROBLEM {kind} {detail}")
    for kind, detail in warnings:
        print(f"WARN {kind} {detail}")
    for kind, detail in notes:
        print(f"NOTE {kind} {detail}")
    print(result(len(problems), f"{plural(len(seen.words), 'word')}, sizes {'measured' if measured else 'not measured'}", len(warnings)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
