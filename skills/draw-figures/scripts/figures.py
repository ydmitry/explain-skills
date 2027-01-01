#!/usr/bin/env python3
"""Figures for a Markdown text: python3 figures.py marks|brief|check|preview|place TEXT [--figures DIR]

A line `Figure: <one sentence>` that stands as a paragraph of its own marks a figure. The Nth mark of TEXT is
drawn as fig-N.svg in the figures folder: figures/<name of the text>/ beside the text, or DIR.

  marks    list the marks and the file each one gets; the last line says how many there are and how many are drawn
  brief    write brief.md into the figures folder, a block for each mark: the hand-over when another agent draws
  check    read the source of every figure and, when the playwright package is installed, measure the drawn
           boxes in a headless browser. One line per finding: PROBLEM blocks, WARN is fixed or its reason
           given, NOTE is advice. The last line starts with `OK` when there is nothing to fix and
           with `FIX` and the number of problems otherwise, then says how many warnings there are
           and whether the sizes were measured. Exit 0 when there is no problem. --no-measure
           skips the browser.
  look     look FILE.svg: measure one figure and write its picture beside it, FILE.png
  preview  write a picture of each figure for a light and a dark screen into --out DIR (a new folder of the
           system's temporary folder by default), and preview.html to open in a browser
  place    finish the files (the mark's sentence as the label, the size, ids of their own, a light ground; or the
           token block, for a figure that reads colour tokens) and write an image line above each mark. Changes nothing while the source check lists a problem.
"""
import argparse
import html
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.parsers import expat

HERE = Path(__file__).resolve().parent
SVG_NS = "http://www.w3.org/2000/svg"
XLINK = "{http://www.w3.org/1999/xlink}href"
MAX_WORDS = 90     # on one figure: a fuller one is work to read
MAX_WIDTH = 760    # a page's text column: one viewBox unit is one CSS pixel at full size
MIN_FONT = 12      # units; a page shows a figure down to four fifths of its size, and 12 x 0.8 stays above 9.5 pixels
SHRINK = 0.8       # so the figures are measured at that size
MIN_CLAIM = 4      # words; a shorter mark names a medium and states no claim
MARK = re.compile(r"Figure:\s+(\S.*?)\s*$")
IMAGE = re.compile(r"!\[.*\]\(\s*<?((?<=<)[^<>]+|[^()<>]+?)>?\s*\)\s*$")     # between < and > a path may hold brackets
ROOT = re.compile(r"<svg\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")
TOKENS = re.compile(r"\s*<style data-tokens[^>]*>.*?</style>", re.S)
TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_][^\W_]*")
BANNED = ("script", "foreignObject", "linearGradient", "radialGradient", "animate", "animateTransform",
          "animateMotion", "set", "image")
COLOUR_PROPS = ("fill", "stroke", "color", "stop-color", "flood-color", "background", "background-color")
NO_COLOUR = {"none", "currentcolor", "transparent", "inherit", "initial", "unset", "context-fill", "context-stroke"}
MIX_WORDS = {"in", "srgb", "srgb-linear", "display-p3", "a98-rgb", "prophoto-rgb", "rec2020", "lab", "oklab", "xyz", "xyz-d50",
             "xyz-d65", "hsl", "hwb", "lch", "oklch", "shorter", "longer", "increasing", "decreasing", "hue", "important"}
SPELLED = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
           "nineteen twenty").split()
FIELDS = ("claim", "shape", "data", "constraints")
TIERS = {"error": "PROBLEM", "warn": "WARN", "advisory": "NOTE"}


# ---- the text and its marks -------------------------------------------------------------------------------

def plain(md: str) -> str:
    """A line of Markdown as the words a reader sees: no backticks, stars or link targets."""
    md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"`+([^`]*)`+", r"\1", md)
    md = re.sub(r"(\*\*|__)(.+?)\1", r"\2", md)
    md = re.sub(r"(?<![\w*])([*_])(.+?)\1(?!\w)", r"\2", md)
    return " ".join(md.split())


def read_marks(text: str, folder: str = "") -> list:
    """The marks of a text in order. Each: n, id, line (from 1), at (index in the lines), claim, alone,
    image (the index of its own image line two lines above it, or None). The line is its own under an earlier number too,
    when it names a figure in the text's folder; of several such lines, one above the other, image is the first."""
    lines, marks, fenced, front = text.split("\n"), [], False, False
    for i, line in enumerate(lines):
        if i == 0 and line.strip() == "---":
            front = True
        elif front:
            front = line.strip() != "---"
        elif re.match(r"\s*(```|~~~)", line):
            fenced = not fenced
        elif not fenced and MARK.match(line):
            n = len(marks) + 1
            alone = (i == 0 or not lines[i - 1].strip()) and (i + 1 >= len(lines) or not lines[i + 1].strip())
            own = i
            while own >= 2 and not lines[own - 1].strip() and (link := IMAGE.match(lines[own - 2])):
                file = Path(link.group(1))
                if file.name != f"fig-{n}.svg" and not (re.fullmatch(r"fig-\d+\.svg", file.name) and file.parent == Path(folder)):
                    break
                own -= 2
            marks.append({"n": n, "id": f"fig-{n}", "line": i + 1, "at": i, "claim": plain(MARK.match(line).group(1)),
                          "alone": alone, "image": own if own < i else None})
    return marks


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


# ---- the brief --------------------------------------------------------------------------------------------

def read_brief(path: Path) -> dict:
    """{figure id: {field: value}}. A field runs on until the next field or heading."""
    blocks, cur, field = {}, None, None
    for line in path.read_text().split("\n"):
        head = re.match(r"##\s+(fig-\d+)\s*$", line)
        if head:
            cur, field = blocks.setdefault(head.group(1), {}), None
        elif line.startswith("#"):
            cur = None
        elif cur is not None:
            f = re.match(rf"({'|'.join(FIELDS)}):\s*(.*)$", line)
            if f:
                field = f.group(1)
                cur[field] = f.group(2).strip()
            elif field and line.strip():
                cur[field] = (cur[field] + " " + line.strip()).strip()
    return blocks


def no_pointers(s: str) -> str:
    """A field of the brief without what stands in parentheses: a pointer to a source allows no label."""
    return re.sub(r"\([^()]*\)", " ", s or "")


def brief(a) -> int:
    marks = read_marks(a.text.read_text())
    path = a.figures / "brief.md"
    a.figures.mkdir(parents=True, exist_ok=True)
    new = updated = 0
    if path.exists():
        lines = path.read_text().rstrip("\n").split("\n")
    else:
        lines = [f"# Figure brief: {a.text.name}", "", f"text: {a.text}",
                 "canvas: 720 wide, or 400 for a text mainly read on a phone; each height from its content",
                 "palette: what each colour means in every figure, for example --ok pass, --error fail, --muted the state before"]
    for m in marks:
        heads = [i for i, line in enumerate(lines) if re.match(rf"##\s+{m['id']}\s*$", line)]
        if not heads:
            lines += ["", f"## {m['id']}", f"claim: {m['claim']}", "shape:", "data:", "constraints:"]
            new += 1
            continue
        end = next((i for i in range(heads[0] + 1, len(lines)) if lines[i].startswith("#")), len(lines))
        at = next((i for i in range(heads[0] + 1, end) if lines[i].startswith("claim:")), None)
        want = f"claim: {m['claim']}"
        if at is None:
            lines.insert(heads[0] + 1, want)
            updated += 1
        elif lines[at] != want:
            lines[at] = want
            updated += 1
    path.write_text("\n".join(lines) + "\n")
    known = {m["id"] for m in marks}
    for fid in read_brief(path):
        if fid not in known:
            print(f"{fid}: the text has no such mark now; remove the block when the figure is gone")
    print(path)
    print(f"{plural(len(marks), 'block')}: {new} new, {updated} updated.")
    return 0


# ---- a figure that types its own colours ------------------------------------------------------------------

def is_free(svg: str) -> bool:
    """Its maker chose the colours: it types each one, or reads names that it gives a colour itself. A figure that reads the
    tokens of tokens.css follows a dark screen by itself."""
    svg = TOKENS.sub("", svg)
    return set(re.findall(r"var\(\s*(--[\w-]+)", svg)) <= set(re.findall(r"(--[\w-]+)\s*:", svg))


def names_on_root(svg: str, fid: str) -> str:
    """A rule on svg or :root that names colours, put on the figure's own id: under that id nothing else is called svg or :root,
    so the names would be lost and the shapes black."""
    return re.sub(r"((?:^|[{}>,\[/])\s*)(?:svg|:root|svg:root)(?=\s*(?:,[^{}]*)?\{[^{}]*--[\w-]+\s*:)", rf"\g<1>#{fid}", svg)


def finish(svg: str, mark: dict) -> str:
    """A figure as it was drawn, with what a text and a page need: the mark's sentence as its label, and ids and style
    rules that no other figure shares. One that types its own colours also gets a light ground, so that they read on
    a dark screen too. Finishing it twice changes nothing."""
    free, svg = is_free(svg), names_on_root(TOKENS.sub("", svg), mark["id"])
    root = ROOT.search(svg)
    if not root:
        return svg
    fid, head, rest = mark["id"], svg[:root.start()], svg[root.end():]
    tag = re.sub(r"\s(?:id|role|width|height|data-own|aria-[\w-]+)=(\"[^\"]*\"|'[^']*')", "", root.group(0))
    label = mark["claim"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    space = "" if re.search(r"\sxmlns=", tag) else f' xmlns="{SVG_NS}"'
    tag = f'<svg{space} id="{fid}"{" data-own=" + chr(34) * 2 if free else ""} role="img" aria-label="{label}"' + tag[4:]
    rest = re.sub(r"\s*<(title|desc)\b[^>]*>.*?</\1>", "", rest, flags=re.S)
    old = {i for i in re.findall(r"\sid=[\"']([^\"']+)[\"']", rest) if not i.startswith(fid + "-")}
    was = re.search(r"\sid=[\"']([^\"']+)", root.group(0))
    name = lambda i: f"{fid}-{i}" if i in old else fid if was and i == was[1] else i
    rest = re.sub(r"(\sid=)([\"'])([^\"']+)\2", lambda m: f"{m[1]}{m[2]}{name(m[3])}{m[2]}", rest)
    rest = re.sub(r"(url\(\s*[\"']?#)([^)\"'\s]+)", lambda m: m[1] + name(m[2]), rest)
    rest = re.sub(r"(href=[\"']#)([^\"']+)", lambda m: m[1] + name(m[2]), rest)

    # What names the root at the start of a selector: this number, an earlier one, svg or :root. One name takes its place, since
    # "#fig-2 #fig-1 .box" and "#fig-2 svg" match nothing. With an svg inside the figure, svg may mean that one: it stays.
    top = rf"(?:\s*(?:{'' if '<svg' in rest else 'svg|'}:root|#fig-\d+)(?![\w-]))+"

    def scope(m):
        def rule(k):
            lead = re.match(r"(?:\s|/\*.*?\*/)*", k[1], re.S)[0]
            own = [re.sub(r"#([\w-]+)", lambda i: "#" + name(i[1]), one.strip()) for one in k[1][len(lead):].split(",")]
            own = [f"#{fid}" + (one[len(at[0]):] if (at := re.match(top, one)) else " " + one) for one in own if one]
            return lead + ", ".join(own) + " {" + k[2] + "}"
        return m[1] + (m[2] if "@" in m[2] else re.sub(r"([^{}]+)\{([^{}]*)\}", rule, m[2])) + m[3]
    rest = re.sub(r"(<style\b[^>]*>)(.*?)(</style>)", scope, rest, flags=re.S)
    box = re.search(r"viewBox=[\"']\s*([-\d.]+)[\s,]+([-\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)", tag)
    if free and box and "data-ground=" not in rest:
        x, y, w, h = box.groups()
        rest = f'\n  <rect data-ground="" x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#ffffff"/>' + rest
    # said as a style too: a rule of the figure's own for every rect outranks the attribute, and would paint the card
    rest = re.sub(r'(<rect data-ground="[^>]* fill="#ffffff")/>', r'\1 style="fill:#ffffff;fill-opacity:1;stroke:none;opacity:1"/>', rest)
    return head + tag + rest


def order_or_axis(labels: list, words=()) -> set:
    """The numbers that state no fact: of a step ("2.", "2nd run", a bare 4 where 1, 2 and 3 stand too), and of the ticks of
    an axis, three or more evenly spaced numbers in one row or one column, or a 0. labels: (text, x, y) of each label.
    Any other bare number is a value, and states none only when `words`, those of the text, spell it out."""
    out, ticks, bare = set(), {}, set()
    for text, x, y in labels:
        marks = {c for c in text if c.isdigit() and not c.isdecimal()}      # circled numbers and the like
        out |= marks | {str(int(unicodedata.numeric(c))) for c in marks}
        said = text.strip()
        step = re.match(r"(?:step\s+)?(\d{1,2})(?:$|[.):](?!\d)|(?:st|nd|rd|th)\b)", said, re.I)
        if step and int(step[1]) <= 20:
            (bare if said == step[1] else out).add(step[1])
        tick = re.fullmatch(r"(-?\d[\d,]*(?:\.\d+)?)\s*(?:%|[a-zA-Z]{1,3})?", said)
        if tick:
            for line in (("x", x), ("y", y)):
                ticks.setdefault(line, []).append(tick[1].replace(",", ""))
    for row in ticks.values():
        v = sorted({float(n) for n in row})
        if len(v) > 2 and max(b - a for a, b in zip(v, v[1:])) - min(b - a for a, b in zip(v, v[1:])) < 1e-6 * max(map(abs, v)):
            out |= set(row)
    first = next(n for n in range(1, 99) if str(n) not in bare | out)       # the first that is missing: the steps end before it
    return out | {n for n in bare if int(n) < first or SPELLED[int(n) - 1] in words}


# ---- reading a figure's source ----------------------------------------------------------------------------

def local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def typed_colour(value: str) -> bool:
    """True when a fill or stroke names a colour itself and does not read a token, also inside color-mix()."""
    v = re.sub(r"url\([^)]*\)", "", value).strip()
    if re.search(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(", v):
        return True
    words = re.findall(r"(?<![\w-])[a-zA-Z][\w-]*(?![\w(-])", re.sub(r"var\(\s*--[\w-]+\s*\)", "", v))
    return any(w.lower() not in NO_COLOUR | MIX_WORDS for w in words)


def declarations(css: str) -> list:
    """(property, value) pairs of a run of declarations."""
    out = []
    for part in css.split(";"):
        if ":" in part:
            prop, value = part.split(":", 1)
            out.append((prop.strip().lower(), value.strip()))
    return out


def number(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def view_box(root):
    """(width, height) of a root's viewBox, or None."""
    parts = re.split(r"[\s,]+", (root.get("viewBox") or "").strip())
    nums = [number(p) for p in parts]
    return (nums[2], nums[3]) if len(nums) == 4 and None not in nums and nums[2] > 0 and nums[3] > 0 else None


DRAWS = set("""svg g defs symbol use marker clippath mask pattern title desc metadata style text tspan textpath rect circle ellipse line polyline
polygon path a switch view image stop lineargradient radialgradient filter animate animatemotion animatetransform mpath set""".split())
RUNS = re.compile(r"(?:javascript|vbscript|data):")


def address(link: str) -> str:
    """A link as a browser has it when it looks at how the link starts."""
    return re.sub(r"[\x00-\x20]+", "", html.unescape(link)).lower()


def unsafe(svg: str) -> list:
    """What in a drawing would run, or ask the web for a file, once it stands in a page: an element that draws nothing, an `on...`
    attribute, a link that is a script, an address in a style. The drawing has to be strict XML and is judged as a page reads
    it: names in any case, `&` as HTML has it, and nothing in it that a page ends sooner than XML does."""
    out, css, inside, reader = [], [], [], expat.ParserCreate()

    def start(tag, attrs):
        if {"title", "desc"} & set(inside):         # there a page reads HTML, in which a style may end inside a comment
            out.append(f"<{tag}> inside a <{inside[-1]}>")
        inside.append(tag.lower())
        if inside[-1] not in DRAWS and not re.fullmatch(r"fe[a-z]+|font-face.*|.+:.+", inside[-1]):     # a:b is a drawing program's own note
            out.append(f"<{tag}>")
        for key, value in attrs.items():
            name, to = key.lower().split(":")[-1], address(value)
            outside = inside[-1] != "a" and re.match(r"[a-z][\w+.-]*:|//", to)
            carried = inside[-1] in ("image", "feimage") and to.startswith("data:image/")
            if re.match("on[a-z]", key.lower()) or (name == "attributename" and to.endswith("href")) \
                    or (name == "href" and (RUNS.match(to) or outside) and not carried):
                out.append(f'{key.split(":")[-1]}="{value[:60]}"')
            elif not key.lower().startswith(("aria-", "data-")):
                css.append(value + ";")

    def doctype(name, system, public, own):
        if own or ">" in f"{system}{public}":
            out.append("a <!DOCTYPE> that a page ends too soon")

    reader.StartElementHandler, reader.StartDoctypeDeclHandler = start, doctype
    reader.EndElementHandler = lambda tag: inside.pop()
    reader.CharacterDataHandler = lambda text: css.append(text) if inside[-1] == "style" else None
    reader.CommentHandler = lambda text: out.append("a comment that a page ends too soon") if text.startswith((">", "->")) else None
    reader.ProcessingInstructionHandler = lambda name, text: out.append(f"<?{name} ...> that a page ends too soon") if ">" in text else None
    try:
        reader.Parse(svg.replace("&", "&amp;"), True)
    except expat.ExpatError as exc:
        out.append(f"broken XML ({exc})")
    styles = re.sub(r"\\([0-9a-fA-F]{1,6})\s?|\\(.)", lambda m: chr(min(int(m[1], 16), 0x10FFFF)) if m[1] else m[2], html.unescape("".join(css)))
    return out + re.findall(r"(?i)@import|url\(\s*[\"']?(?:(?!data:)[a-z][\w+.-]*:|//)", styles)


VALUE_SHAPES = ("n-of-m fill", "filled track", "threshold meter", "pie")   # shapes whose geometry is a number


def outline(el, tag):
    """The length of a circle's or an ellipse's outline from its radii, or None."""
    r, rx, ry = (number(el.get(k)) for k in ("r", "rx", "ry"))
    if tag == "circle" and r and r > 0:
        return 2 * math.pi * r
    if tag == "ellipse" and rx and ry and rx > 0 and ry > 0:
        return math.pi * (3 * (rx + ry) - math.sqrt((3 * rx + ry) * (rx + 3 * ry)))
    return None


def dash_spans(dash, offset, total):
    """The stretches [(start, end)] of an outline of length total that a dash pattern draws, or None."""
    pattern = dash * (len(dash) % 2 + 1)
    period = sum(d for d in pattern if d is not None)
    if None in pattern or min(pattern) < 0 or period <= 0 or total / period > 10000:
        return None
    spans, pos = [], -(offset % period)
    while pos < total:
        for i, seg in enumerate(pattern):
            if i % 2 == 0 and min(pos + seg, total) > max(pos, 0):
                spans.append((max(pos, 0), min(pos + seg, total)))
            pos += seg
    return spans


def value_findings(root, allowed_n, shape) -> list:
    """Is each mark that carries its number as data-value drawn in proportion to it? (tier, type, detail)."""
    out, bars, lines, shares, rings = [], {}, {}, {}, {}
    parents = {c: p for p in root.iter() for c in p}
    near = lambda got, want, scale: abs(got - want) <= max(1.5, 0.03 * scale)
    marked = [el for el in root.iter() if el.get("data-value") is not None]
    rects = [el for el in root.iter() if local(el.tag) == "rect" and el.get("data-value") is None]
    box = lambda el: tuple(number(el.get(k)) or 0.0 for k in ("x", "y", "width", "height"))
    for el in marked:
        tag, raw = local(el.tag), el.get("data-value")
        v, whole = number(raw), number(el.get("data-of"))
        if v is None or (el.get("data-of") is not None and not whole):
            out.append(("PROBLEM", "value-mismatch", f'<{tag} data-value="{raw}">: data-value and data-of are numbers'))
            continue
        for shown in (raw, el.get("data-of")):
            if shown is not None and not tokens(shown)[1] <= allowed_n:
                out.append(("PROBLEM", "value-not-in-text", f'data-value or data-of "{shown}" stands in neither the text nor the brief'))
        what = f'<{tag} data-value="{raw}"' + (f' data-of="{el.get("data-of")}">' if whole else ">")
        if tag == "g":                                             # cells: one child shape for one of the whole
            cells = [c for c in el if local(c.tag) in ("rect", "circle", "path", "use", "ellipse", "polygon")]
            on = sum(c.get("data-on") is not None for c in cells)
            if on != v or (whole and len(cells) != whole):
                out.append(("PROBLEM", "value-mismatch", f"{what} holds {len(cells)} cell(s), {on} of them with data-on: "
                            f"draw {raw} cell(s) with data-on" + (f" of {el.get('data-of')}" if whole else "")))
        elif tag in ("circle", "ellipse", "path") and el.get("stroke-dasharray"):   # a ring filled to a share
            dash = [number(d) for d in re.split(r"[\s,]+", el.get("stroke-dasharray").strip())]
            total = number(el.get("pathLength")) or outline(el, tag) or (dash[1] if len(dash) > 1 else None)
            spans = dash_spans(dash, number(el.get("stroke-dashoffset")) or 0.0, total) if total and total > 0 else None
            if whole and spans is not None:
                filled = sum(b - a for a, b in spans) / total
                if abs(filled - v / whole) > 0.02:
                    out.append(("PROBLEM", "value-mismatch", f"{what} is filled to {filled:.0%} and its numbers say {v / whole:.0%}"))
                # slices of one pie: one outline, so each starts where the ones before it end
                key = (parents.get(el), tag, el.get("transform"), el.get("d")) + tuple(el.get(k) for k in ("cx", "cy", "r", "rx", "ry"))
                rings.setdefault(key, []).append((spans, total, what))
        elif tag == "rect" and whole:                              # a share against its track
            x, y, w, h = box(el)
            flat = [t for t in rects if abs(box(t)[1] - y) <= 0.5 and abs(box(t)[3] - h) <= 0.5 and abs(box(t)[0] - x) <= 0.5 and box(t)[2] > w]
            tall = [t for t in rects if abs(box(t)[0] - x) <= 0.5 and abs(box(t)[2] - w) <= 0.5 and abs(box(t)[1] + box(t)[3] - y - h) <= 0.5 and box(t)[3] > h]
            if flat or tall:
                got, full = (w, max(box(t)[2] for t in flat)) if flat else (h, max(box(t)[3] for t in tall))
                if not near(got, full * v / whole, full):
                    out.append(("PROBLEM", "value-mismatch", f"{what} is {got:g} long on a track of {full:g}: {v:g} of {whole:g} is {full * v / whole:g}"))
                # (units for one of the value, the track's length, is it flat, where it starts)
                shares.setdefault(el.get("data-scale", ""), []).append((full / whole, full, bool(flat), x if flat else y + h))
            else:
                out.append(("WARN", "value-no-track", f"{what} has no track to be measured against: draw the whole as a rect "
                            "that starts where the share starts, with the same thickness"))
        elif tag == "rect":
            bars.setdefault(el.get("data-scale", ""), []).append((v, box(el), what))
        elif tag == "line":
            lines.setdefault(el.get("data-scale", ""), []).append((v, tuple(number(el.get(k)) or 0.0 for k in ("x1", "y1", "x2", "y2")), what))
    for scale in sorted(set(bars) | set(lines)):
        group = bars.get(scale, [])
        if not group:                                              # no bars: a limit across a share is read on the track
            for v, (x1, y1, x2, y2), what in lines.get(scale, []):
                if not shares.get(scale):
                    out.append(("WARN", "value-no-scale", f"{what} has no bar or track with a data-value to be measured on: "
                                "put data-value on the bars it crosses, or take it off the line"))
                    continue
                per, full, is_flat, start = shares[scale][0]
                if abs(x1 - x2 if is_flat else y1 - y2) > 0.5:
                    continue
                got = x1 - start if is_flat else start - y1
                if not near(got, per * v, full):
                    out.append(("PROBLEM", "value-mismatch", f"{what} stands {got:g} from where the track starts; on its scale {v:g} is {per * v:g}"))
            continue
        flat = all(abs(b[3] - group[0][1][3]) <= 0.5 for _, b, _ in group)
        tall = all(abs(b[2] - group[0][1][2]) <= 0.5 for _, b, _ in group)
        if len(group) > 1 and not flat and not tall:
            out.append(("WARN", "value-scale-unclear", "the marks with data-value share neither a height nor a width, so their lengths "
                        "cannot be compared: give bars on one scale one thickness, or a data-scale name of its own to each scale"))
            continue
        length = (lambda b: b[2]) if flat or not tall else (lambda b: b[3])
        top_v, top_box, _ = max(group, key=lambda g: g[0])
        if not top_v:
            continue
        per, longest = length(top_box) / top_v, length(top_box)
        for v, b, what in group:
            if not near(length(b), per * v, longest):
                out.append(("PROBLEM", "value-mismatch", f"{what} is {length(b):g} long; on the scale of the bar for {top_v:g} "
                            f"({longest:g} long) it is {per * v:g}"))
        for v, (x1, y1, x2, y2), what in lines.get(scale, []):       # a limit: a line across the bars, at its value
            if flat or not tall:
                if abs(x1 - x2) > 0.5:
                    continue
                got = x1 - min(b[0] for _, b, _ in group)
            else:
                if abs(y1 - y2) > 0.5:
                    continue
                got = max(b[1] + b[3] for _, b, _ in group) - y1
            if not near(got, per * v, longest):
                out.append(("PROBLEM", "value-mismatch", f"{what} stands {got:g} from where the bars start; on their scale {v:g} is {per * v:g}"))
    for slices in rings.values():
        if len(slices) < 2:
            continue
        laid, end, told = sorted((a, b, total, what) for spans, total, what in slices for a, b in spans), None, set()
        for a, b, total, what in laid:
            if end is not None and a < end - 0.02 * total and what not in told:
                told.add(what)
                out.append(("PROBLEM", "value-mismatch", f"{what} lies on another slice of the same circle: start it where the slices "
                            "before it end, with stroke-dashoffset at minus what they took"))
            end = b if end is None else max(end, b)
    if not marked and shape in VALUE_SHAPES:
        out.append(("WARN", "values-not-marked", f'the shape is "{shape}" and no mark carries its number: put data-value (and data-of '
                    "for a share) on each bar, ring or group of cells, so the check can compare the drawing with its numbers"))
    return out


def source_findings(mark: dict, path: Path, text_tokens, block) -> list:
    """What the source of one figure file shows, as (tier, where, type, detail)."""
    fid, out = mark["id"], []

    def problem(kind, detail=""):
        out.append(("PROBLEM", fid, kind, detail))

    if not path.exists():
        problem("not-drawn", f"no {path.name} for the mark on line {mark['line']}")
        return out
    raw = finish(path.read_text(), mark)
    free = is_free(raw)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        problem("not-xml", f"{exc}: a label needs &amp; for & and &lt; for <, and every tag closes")
        return out
    if local(root.tag) != "svg":
        problem("not-xml", f"the root is <{local(root.tag)}>, not <svg>")
        return out
    box = view_box(root)
    if not box:
        problem("no-viewbox", 'the root needs viewBox="0 0 W H"')
    else:
        if box[0] > MAX_WIDTH:
            problem("too-wide", f"the viewBox is {box[0]:g} wide; {MAX_WIDTH} at most")
    ids, refs, css_rules, decls, shown, plain_numbers, labels = [], [], [], [], [], [], []
    for el in root.iter():
        tag = local(el.tag)
        if tag in BANNED:
            problem("banned-element", f"<{tag}>")
        if tag == "style":
            if el.get("data-tokens") is None:
                css_rules.append(re.sub(r"/\*.*?\*/", "", el.text or "", flags=re.S))
            continue
        if tag in ("text", "title", "desc"):
            shown.append(" ".join(el.itertext()))
        if tag == "text":
            labels.append((" ".join("".join(el.itertext()).split()), el.get("x"), el.get("y")))
            if el.get("data-from"):
                plain_numbers.append(el)
        if el is not root and el.get("id") is not None:
            ids.append(el.get("id"))
        for key, value in el.attrib.items():
            name = local(key)
            if name == "href" or key == XLINK:
                if value.startswith("#"):
                    refs.append(value[1:])
                else:
                    problem("external-ref", f'{name}="{value[:60]}"')
            for ref in re.findall(r"url\(\s*[\"']?([^)\"']*)", value):
                if ref.startswith("#"):
                    refs.append(ref[1:])
                else:
                    problem("external-ref", f"url({ref[:60]})")
            if name == "style":
                decls += declarations(value)
            elif name in COLOUR_PROPS or name in ("font-family", "font-size"):
                decls.append((name, value))
            if name in ("x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "width", "height", "r", "rx", "ry", "points", "d") \
                    and re.search(r"\bNaN\b", value):
                problem("nan-coord", f'<{tag} {name}="{value[:40]}">')
            if name in ("width", "height", "r", "rx", "ry") and (number(value) or 0) < 0:
                problem("negative-size", f'<{tag} {name}="{value}">')
    for what in unsafe(bare(raw)):
        if not any(what == detail for *_, detail in out):
            problem("unsafe", f"{what}: a page shows no figure that could run something or fetch a file. Take it out")
    for css in css_rules:
        for at in sorted(set(re.findall(r"@[\w-]+", css))):
            problem("at-rule", f"{at}: a figure holds no at-rule; the tokens already turn with the screen")
        for _, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            decls += declarations(body)
            for ref in re.findall(r"url\(\s*[\"']?([^)\"']*)", body):
                refs.append(ref[1:]) if ref.startswith("#") else problem("external-ref", f"url({ref[:60]})")
    if free:                                # its colours and fonts are its maker's
        decls = [(prop, value) for prop, value in decls if prop == "font-size"]
    known = set(re.findall(r"(--[\w-]+)\s*:", token_css())) | {p for p, _ in decls if p.startswith("--")}
    for prop, value in decls:
        if (prop in COLOUR_PROPS or prop.startswith("--")) and typed_colour(value):
            problem("raw-color", f"{prop}: {value[:40]}; read a token, for example var(--text)")
        for name in re.findall(r"var\(\s*(--[\w-]+)", value) if prop in COLOUR_PROPS or prop.startswith("--") else ():
            if name.lower() not in known:
                problem("raw-color", f"{prop}: {value[:40]}; {name} is no token of tokens.css: read one, for example var(--text)")
        if prop == "font-family" and not re.fullmatch(r"var\(\s*--font-(?:body|mono)\s*\)|inherit", value.strip()):
            problem("typed-font", f"font-family: {value[:40]}; only var(--font-body) or var(--font-mono)")
        size = re.fullmatch(r"([\d.]+)\s*(?:px)?", value.strip()) if prop == "font-size" else None
        if size and float(size.group(1)) < MIN_FONT:
            problem("text-too-small", f"font-size {size.group(1)}; {MIN_FONT} at least: a page shows a figure at four fifths of its size")
    for i in sorted(set(ids)):
        if ids.count(i) > 1:
            problem("duplicate-id", f'id="{i}" is defined {ids.count(i)} times')
    for ref in sorted(set(refs)):
        if ref not in ids and ref != fid:
            problem("unresolved-ref", f"#{ref} is defined nowhere in the file")

    words, numbers = tokens(" ".join(shown))
    allowed_w, allowed_n = text_tokens
    if block is not None:
        if block.get("claim", "") != mark["claim"]:
            problem("brief-claim-differs", f'the brief says "{block.get("claim", "")}"; run `brief` again')
        empty = [f for f in ("shape", "data") if not block.get(f)]
        if empty:
            problem("brief-incomplete", f"fill {' and '.join(empty)} in the block of {fid}")
        more_w, more_n = tokens(" ".join(no_pointers(block.get(f)) for f in ("shape", "data", "constraints")))
        allowed_w, allowed_n = allowed_w | more_w, allowed_n | more_n
        missing = sorted(tokens(no_pointers(block.get("data")))[1] - numbers)
        if missing:
            problem("value-not-drawn", f"the brief's data has {', '.join(missing)} and the figure does not show it "
                    '(a number outside parentheses on the data line is a value to draw: write "the top row", not "row 1")')
    for el in plain_numbers:                # worked out from the text's numbers, and it says how
        said = " ".join("".join(el.itertext()).split())
        allowed_n = allowed_n | tokens(said)[1]
        if el.get("data-from").strip().lower().startswith("example"):
            if not re.search(r"\bexample|\be\.g\.", " ".join(shown), re.I):
                problem("unnamed-example", f'"{said}" is an example value: write the word "example" where the reader sees it')
            continue
        out.append(("NOTE", fid, "worked-out", f'"{said}" from {el.get("data-from")}: work it out once more'))
    allowed_n = allowed_n | order_or_axis(labels, allowed_w)
    said = sum(len(t.split()) for t, _, _ in labels)
    if free and said > MAX_WORDS:
        out.append(("WARN", fid, "too-full", f"{said} words; {MAX_WORDS} at most. Take out what the drawing already shows, a case that the "
                    "claim does not name, a second example"))
    named = {t for t in re.findall(r"[A-Za-z_][\w.]*\(\)|\w+_\w+|\b[a-z]+[A-Z]\w*|\w+::\w+", " ".join(shown))}
    named = sorted(t for t in named if tokens(t)[0] - allowed_w)
    if named:
        out.append(("NOTE", fid, "new-names", f"the text does not have: {', '.join(named)}. Is each one real?"))
    if numbers - allowed_n:
        out.append(("WARN" if free else "PROBLEM", fid, "new-numbers", f"the text does not have: {', '.join(sorted(numbers - allowed_n))}. A picked example "
                    "may stay when nobody can take it for a measurement; else write the text's number"))
    for tier, kind, detail in value_findings(root, allowed_n, (block or {}).get("shape", "").strip().strip("`")):
        out.append((tier, fid, kind, detail))
    return out


def placed_claim(path: Path):
    """The sentence that `place` wrote into a figure file as its label; None for a file it never finished: that label is its maker's."""
    svg = path.read_text() if path.exists() else ""
    root = ROOT.search(svg)
    placed = root and ("data-own=" in root.group(0) or TOKENS.search(svg))
    label = re.search(r"\saria-label=(\"[^\"]*\"|'[^']*')", root.group(0)) if placed else None
    return " ".join(html.unescape(label.group(1)[1:-1]).split()) if label else None


def claim_findings(mark: dict, path: Path, marks: list) -> list:
    """Does a placed figure still stand under the claim it was drawn for? The files go by number, so an edit of the text can part
    them. Another mark's sentence is proof of that. A sentence that no mark has may be this mark's own before it was
    reworded, so it is asked about only when most of its words are gone."""
    was = placed_claim(path)
    if was is None or was == mark["claim"]:
        return []
    home = next((m["id"] for m in marks if m["claim"] == was), None)
    if home:
        return [("PROBLEM", mark["id"], "another-marks-drawing", f'{path.name} was placed for "{was}", the mark of {home} now: rename '
                 "the files so that each has the number of its mark. Was it drawn anew for this one? Then take the aria-label out of its root")]
    old, new = (set().union(*tokens(s)) for s in (was, mark["claim"]))
    if 2 * len(old & new) < min(len(old), len(new)):
        return [("WARN", mark["id"], "mark-rewritten", f'{path.name} was placed for "{was}": does it show what the mark says now? If not, draw it anew')]
    return []


def source_check(a):
    """(marks, findings, figures that parsed as [(id, svg text, width)]) for a text."""
    text = a.text.read_text()
    marks, found, drawn = read_marks(text, os.path.relpath(a.figures, a.text.parent)), [], []
    for m in marks:
        if not m["alone"]:
            found.append(("PROBLEM", "", "mark-not-alone", f"line {m['line']}: put a blank line above and below the Figure: line"))
        if len(m["claim"].split()) < MIN_CLAIM:
            found.append(("PROBLEM", "", "mark-too-short", f'line {m["line"]}: "{m["claim"]}" states no claim; write the sentence the figure shows'))
    blocks = None
    if marks and (a.figures / "brief.md").exists():
        blocks = read_brief(a.figures / "brief.md")
    # not the image lines of `place`: they hold each mark as it was then, so a number corrected since would still pass in the drawing
    text_tokens = tokens("\n".join(line for line in text.split("\n")
                                   if not ((link := IMAGE.match(line)) and re.fullmatch(r"fig-\d+\.svg", Path(link.group(1)).name))))
    for m in marks:
        path = a.figures / f"{m['id']}.svg"
        block = None
        if blocks is not None:
            block = blocks.get(m["id"])
            if block is None:
                found.append(("PROBLEM", m["id"], "brief-block-missing", "the brief has no block for it: run `brief` again"))
        mine = claim_findings(m, path, marks) + source_findings(m, path, text_tokens, block)
        found += mine
        if path.exists() and not any(k in ("not-xml",) for _, _, k, _ in mine):
            box = view_box(ET.fromstring(finish(path.read_text(), m)))      # as it was checked: without its maker's own title
            drawn.append((m["id"], finish(path.read_text(), m), box[0] if box else MAX_WIDTH))
    drawn = [d for d in drawn if not any(where == d[0] and kind == "unsafe" for _, where, kind, _ in found)]      # no browser opens it
    if a.figures.is_dir():
        for extra in sorted(a.figures.glob("fig-*.svg")):
            n = re.fullmatch(r"fig-(\d+)", extra.stem)
            if n and int(n.group(1)) > len(marks):
                home = next((m["id"] for m in marks if m["claim"] == placed_claim(extra) != placed_claim(a.figures / f"{m['id']}.svg")), None)
                found.append(("PROBLEM", "", "extra-file", f"{extra.name} " + (f"was placed for the claim of {home}: rename it to {home}.svg" if home
                              else "has no mark in the text: remove the file or restore the mark")))
    return marks, found, drawn


def show(found: list) -> int:
    """Print the findings; the number of problems."""
    for tier, where, kind, detail in found:
        print(f"{tier} {where + ': ' if where else ''}{kind} {detail}".rstrip())
    return sum(tier == "PROBLEM" for tier, _, _, _ in found)


# ---- the page the figures are measured and pictured in ----------------------------------------------------

def token_css() -> str:
    """tokens.css without its comments."""
    return re.sub(r"/\*.*?\*/", "", (HERE.parent / "assets" / "tokens.css").read_text(), flags=re.S).strip()


def token_block() -> str:
    """What `place` writes into a figure file: the tokens for both screens, the ground, the default text."""
    return ('<style data-tokens="1">\n' + token_css() + "\n"
            ":root { background: var(--surface); font-family: var(--font-body); }\n"
            "text { fill: var(--text); }\n</style>")


def bare(svg: str) -> str:
    """A figure file as it stands inline in a page: no XML declaration, no token block, no typed size."""
    svg = TOKENS.sub("", re.sub(r"<\?xml[^>]*\?>", "", svg))
    root = ROOT.search(svg)
    if not root:
        return svg
    tag = re.sub(r"\s(?:width|height)=(\"[^\"]*\"|'[^']*')", "", root.group(0))
    return svg[:root.start()] + tag + svg[root.end():]


def host_page(figs: list, switch=False) -> str:
    """One HTML page with every figure inline on its ground, as a page of the text would show it."""
    css = token_css()
    light, dark = css.split("@media", 1)
    dark_decls = re.search(r":root\s*\{(.*?)\}", dark, re.S).group(1)
    size = 1 if switch else SHRINK  # pictures at full size; measuring at the smallest size a page shows
    panels = "\n".join(f'<div class="fig" style="max-width:{w * size:g}px">{bare(svg)}</div>' for _, svg, w in figs)
    button = ('<button onclick="var r=document.documentElement;r.dataset.theme=r.dataset.theme===\'dark\'?\'light\':\'dark\'">'
              "light / dark</button>") if switch else ""
    return f"""<!doctype html>
<html lang="en" data-theme="light"><head><meta charset="utf-8"><title>figures</title>
<style>
{light}
:root[data-theme="dark"] {{{dark_decls}}}
body {{ margin: 0; background: var(--bg); }}
main {{ width: {MAX_WIDTH + 2}px; margin: 0 auto; padding: 16px 0; }}
.fig {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; margin: 0 0 24px; }}
.fig svg {{ display: block; width: 100%; height: auto; }}
.fig svg:not([data-own]) {{ font-family: var(--font-body); }}
.fig svg:not([data-own]) text {{ fill: var(--text); }}
</style></head>
<body><main>
{button}
{panels}
</main></body></html>
"""


def browser_error(exc) -> str:
    """The first line of an error that says what failed."""
    for line in str(exc).splitlines():
        if line.strip() and not re.match(r"[─-╿]", line.strip()):
            return line.strip()
    return type(exc).__name__


def in_browser(figs: list, work, out: Path = None):
    """Open the figures in a headless browser and call work(page). (result, why it did not run)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, (f"the playwright package is not importable from {sys.executable}; "
                      "install it only where your instructions allow installing packages")
    with tempfile.TemporaryDirectory() as tmp:
        page_path = (out or Path(tmp)) / ("preview.html" if out else "figures.html")
        page_path.write_text(host_page(figs, switch=out is not None))
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(viewport={"width": 1440, "height": 2000}, device_scale_factor=2)
                page.goto(page_path.resolve().as_uri())
                page.wait_for_timeout(200)
                result = work(page)
                browser.close()
        except Exception as exc:  # the browser is missing or did not start: say so, measure nothing
            return None, f"the browser did not start ({browser_error(exc)}); `python3 -m playwright install chromium` where installing is allowed"
    return result, ""


def check(a) -> int:
    marks, found, drawn = source_check(a)
    measured = False
    if drawn and not a.no_measure:
        js = (HERE / "svg_geom_lint.js").read_text()
        result, why = in_browser(drawn, lambda page: page.evaluate(js))
        if result is None:
            found.append(("NOTE", "", "", f"measured checks did not run: {why}"))
        else:
            measured = True
            found = [f for f in found if f[2] != "text-too-small"]
            order = {"error": 0, "warn": 1, "advisory": 2}
            for f in sorted(result, key=lambda f: (f.get("svg", ""), order.get(f.get("tier"), 3))):
                tier, where, kind = TIERS.get(f.pop("tier", ""), "NOTE"), f.pop("svg", ""), f.pop("type", "")
                if kind in ("split-label", "manifest-missing", "dead-canvas"):
                    continue                # how a label is split, arrows listed and space filled is its maker's
                if kind == "edge-through-node":
                    tier = "WARN"           # an arrow may lead into a group, or carry a label on a box
                elif tier == "WARN" and kind in ("text-collision", "zone-invisible"):
                    tier = "NOTE"           # two lines set close, a box of the ground's own colour with an outline
                found.append((tier, where, kind, json.dumps(f, ensure_ascii=False)))
    problems = show(found)
    print(last_line(problems, f"{plural(len(marks), 'mark')}, sizes {'measured' if measured else 'not measured'}",
                    sum(tier == 'WARN' for tier, _, _, _ in found)))
    return 1 if problems else 0


def look(a) -> int:
    """One SVG file as a reader will see it on a white page: its faults of drawing, and its picture beside it."""
    svg = a.text.read_text()
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        print(f"- not-xml: {exc}. A label needs &amp; for & and &lt; for <, and every tag closes")
        return 1
    box = view_box(root)
    if not box:
        print('- no-viewbox: the root needs viewBox="0 0 W H"')
        return 1
    faults = unsafe(bare(svg))
    if faults:                              # before a browser opens it
        print("\n".join(f"- unsafe: {what}. A page shows no figure that could run something or fetch a file. Take it out" for what in faults))
        return 1
    names = sorted(set(re.findall(r"var\(\s*(--[\w-]+)", svg)) - set(re.findall(r"(--[\w-]+)\s*:", svg)))
    if names:
        faults.append(f"undefined-colour: {', '.join(names)} is defined nowhere, so it shows black. Write the colour itself")
    if "font-family" not in svg:
        faults.append('no-font: set font-family="system-ui, sans-serif" on the root')
    said = sum(len(" ".join(el.itertext()).split()) for el in root.iter() if local(el.tag) == "text")
    if said > MAX_WORDS:
        faults.append(f"too-full: {said} words, {MAX_WORDS} at most. Take out what the drawing already shows")
    js, png = (HERE / "svg_geom_lint.js").read_text(), a.text.with_suffix(".png")
    page_html = ("<!doctype html><meta charset=utf-8><style>body{margin:0;background:#fff}.fig{width:%gpx}.fig svg{display:block;width:100%%;height:auto}</style>"
                 '<div class="fig">%s</div>') % (min(box[0], MAX_WIDTH), re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg))

    def shoot(page):
        page.set_content(page_html)
        page.locator(".fig").first.screenshot(path=str(png))
        return page.evaluate(js)

    result, why = in_browser([], shoot)
    if result is None:
        print("\n".join("- " + f for f in faults))
        print(f"NOTE no picture: {why}")
        return 0
    for f in result:
        if f.get("tier") in ("error", "warn") and f.get("type") not in ("split-label", "manifest-missing", "dead-canvas", "zone-invisible", "text-too-small"):
            f.pop("svg", None), f.pop("tier", None)
            faults.append(f"{f.pop('type', '')}: {json.dumps(f, ensure_ascii=False)}")
    print("\n".join("- " + f for f in faults) + ("\n" if faults else "") + f"{plural(len(faults), 'possible fault')}. The picture: {png}")
    return 0


def preview(a) -> int:
    marks, found, drawn = source_check(a)
    if not drawn:
        print("nothing to show: no figure file that parses and is safe to open")
        return 1
    out = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="figures-preview-"))
    out.mkdir(parents=True, exist_ok=True)

    def shoot(page):
        paths = []
        for theme, suffix in (("light", ""), ("dark", "-dark")):
            page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
            for i, (fid, _, _) in enumerate(drawn):
                path = out / f"{fid}{suffix}.png"
                page.locator(".fig").nth(i).screenshot(path=str(path))
                paths.append(path)
        return paths

    paths, why = in_browser(drawn, shoot, out)
    if paths is None:
        (out / "preview.html").write_text(host_page(drawn, switch=True))
        print(f"NOTE no pictures: {why}")
        print(f"open {out / 'preview.html'} in a browser and look at each figure there")
        return 0
    for p in paths:
        print(p)
    print(out / "preview.html")
    print(f"{plural(len(paths), 'picture')} made.")
    return 0


# ---- finishing the files ----------------------------------------------------------------------------------

def stamp(svg: str, width: float, height: float) -> str:
    """The figure file with its size on the root and, when it reads tokens, the token block as its first child."""
    svg = TOKENS.sub("", svg)
    root = ROOT.search(svg)
    tag = re.sub(r"\s(?:width|height)=(\"[^\"]*\"|'[^']*')", "", root.group(0))
    tag = tag[:-1].rstrip() + f' width="{width:g}" height="{height:g}">'
    if is_free(svg):
        return svg[:root.start()] + tag + svg[root.end():]
    return svg[:root.start()] + tag + "\n  " + token_block() + svg[root.end():]


def write_back(path: Path, text: str):
    """Write a file again with the line ends most of its lines have, "\\r\\n" in one from Windows: else each line counts as changed."""
    was = path.read_bytes()
    with path.open("w", newline="\r\n" if 2 * was.count(b"\r\n") > was.count(b"\n") else "\n") as f:
        f.write(text)


def place(a) -> int:
    marks, found, drawn = source_check(a)
    problems = show(found)
    if problems:
        print(f"FIX: {plural(problems, 'problem')}. Nothing was placed: fix what the check lists first.")
        return 1
    lines = a.text.read_text().split("\n")
    for m in reversed(marks):
        path = a.figures / f"{m['id']}.svg"
        svg = path.read_text()
        done = finish(svg, m)
        done = stamp(done, *view_box(ET.fromstring(done)))
        if done != svg:
            write_back(path, done)
        target = Path(os.path.relpath(path, a.text.parent)).as_posix()
        if re.search(r"[\s()]", target):
            target = f"<{target}>"
        alt = m["claim"].replace("[", "\\[").replace("]", "\\]")
        image = f"![{alt}]({target})"
        if m["image"] is not None:
            lines[m["image"]:m["at"]] = [image, ""]
        else:
            lines[m["at"]:m["at"]] = [image, ""]
    write_back(a.text, "\n".join(lines))
    for m in marks:
        print(f"{m['id']}: placed")
    print(f"{plural(len(marks), 'figure')} placed.")
    return 0


def list_marks(a) -> int:
    marks = read_marks(a.text.read_text())
    if marks:
        a.figures.mkdir(parents=True, exist_ok=True)
    drawn = 0
    for m in marks:
        path = a.figures / f"{m['id']}.svg"
        drawn += path.exists()
        where = Path(os.path.relpath(path, a.text.parent)).as_posix()
        print(f"{m['id']}  line {m['line']}  {where}  {'drawn' if path.exists() else 'not drawn'}  {m['claim']}")
    print(f"{plural(len(marks), 'mark')}, {drawn} drawn.")
    return 0


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def last_line(problems: int, checked: str, warnings: int = 0) -> str:
    """The last line, in words: OK or FIX first, then what was looked at."""
    warn = f", {plural(warnings, 'warning')}" if warnings else ""
    return f"{'FIX: ' + plural(problems, 'problem') if problems else 'OK: nothing to fix'}{warn}. Checked: {checked}."


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("marks", list_marks), ("brief", brief), ("check", check), ("look", look), ("preview", preview), ("place", place)):
        p = sub.add_parser(name)
        p.add_argument("text", type=Path)
        p.add_argument("--figures", type=Path, help="the figures folder, if not figures/<name of the text>/ beside the text")
        p.set_defaults(fn=fn)
        if name == "check":
            p.add_argument("--no-measure", action="store_true", help="read the sources only, start no browser")
        if name == "preview":
            p.add_argument("--out", help="the folder for the pictures")
    a = ap.parse_args(argv)
    if not a.text.is_file():
        print(f"no such file: {a.text}")
        return 2
    a.figures = a.figures or a.text.parent / "figures" / a.text.stem
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
