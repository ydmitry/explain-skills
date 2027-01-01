#!/usr/bin/env python3
"""Render a Markdown text as one HTML page: python3 render.py TEXT [-o PAGE] [--title T] [--figures DIR]

The page says what the text says and nothing else: the only words it adds are a list of the sections and
two switches, in a bar, and in a walk through code a list of its stops. It asks the network for nothing. A `Figure: <sentence>` line becomes the Nth figure,
taken from fig-N.svg in figures/<name of the text>/ beside the text (or DIR), with the sentence as caption.

What it renders: headings, paragraphs, bold, italic, strike, code, links, lists that nest, tables, fenced
code (codeblock.py: a path above it, hints below it, diff, console, a pair), quotes, rules, local pictures. What it cannot render it refuses, with the line: raw HTML, a `mermaid`
block, a picture from the web, a footnote, a link or a figure that could run a script, a mark with no figure file, a hint that fits no line of its code when others do. Then it writes no page.

Prints the page's path and a line such as `Page written: 4 sections, 2 figures.`, or `ERROR line N: ...` lines and
a last line that starts with `FIX` (exit 1). It writes over a page of its own and over no other file.
"""
import argparse
import base64
import html.entities
import re
import sys
from pathlib import Path
from xml.parsers import expat

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import codeblock  # noqa: E402

MARK = re.compile(r"Figure:\s+(\S.*?)\s*$")
IMAGE = re.compile(r"!\[(.*)\]\(\s*<?((?<=<)[^<>]+|[^()<>]+?)>?\s*\)\s*$")     # between < and > a path may hold brackets
ITEM = re.compile(r"(\s*)([-*+]|\d+[.)])\s+(.*)$")
FENCE = re.compile(r"\s*(```+|~~~+)\s*([\w+-]*)([^`]*)$")
ROW_RULE = re.compile(r"\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")
ROOT = re.compile(r"<svg\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")
TOKENS = re.compile(r"\s*<style data-tokens[^>]*>.*?</style>", re.S)
ABBREV = re.compile(r"(?i)\b(?:e\.g|i\.e|etc|vs|approx|incl|cf|ca|fig)\.$")
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
        ".webp": "image/webp", ".svg": "image/svg+xml"}
SHRINK = 0.8  # a figure is shown at its drawn size down to this share of it, then it scrolls sideways
ROW_LINKS, ROW_SHARE = 3, 0.5  # a paragraph or an item with this many links, which hold this share of its words, is a row of chips
# bold inside italic or italic inside bold: the outer mark (one or two of a character), then text that holds whole pairs of the other one
OTHER, REST = r"(?(two)(?P=nc)|(?P=nc){2})", r"(?:`[^`]+`|\\.|(?!(?P=nc))[^`\\])"
NEST = (rf"(?<![\w*])(?P<nc>[*_])(?P<two>(?P=nc))??(?=\S)(?P<ntext>{REST}*(?:{OTHER}(?=\S){REST}+(?<=\S){OTHER}{REST}*)+)"
        r"(?<=\S)(?P=nc)(?(two)(?P=nc))(?![\w*])")
SEP = re.compile(r"(</a>)([,;·|/])(\s+)(?=<a )")


def inside(q: str) -> str:
    """The pattern for what stands between two marks, with `q` a name for its backticks. Code is taken whole, so a mark in it closes
    nothing; a backtick with no partner is a letter. Each character can be read in one way only, so a mark that never closes costs no time."""
    return rf"(?:(?P<{q}>`+)(?!`)(?:(?:(?!(?P={q})).)+(?P={q})|(?!.*(?P={q})))|[^`])+?"


INLINE = re.compile(
    r"(?P<code>(?P<cd>`+)(?P<ctext>.+?)(?P=cd))"
    r"|(?P<image>!\[[^\]]*\]\([^)]*\))"
    r"|(?P<link>\[(?P<ltext>(?:[^\[\]]|\[[^\]]*\])+)\]\(\s*<?(?P<lurl>(?:[^\s()>]|\([^\s()>]*\))+)>?(?:\s+\"[^\"]*\")?\s*\))"
    r"|(?P<auto><(?P<aurl>(?:https?://|mailto:)[^>\s]+)>)"
    rf"|(?P<nest>{NEST})"
    r"|(?P<note>\[\^[^\]]+\])"
    r"|(?P<tag></?[a-zA-Z][\w-]*(?:\s[^<>]*)?/?>|<!--)"
    r"|(?P<bold>(?P<bd>\*\*|__)(?=\S)(?P<btext>" + inside("bq") + r")(?<=\S)(?P=bd))"
    r"|(?P<strike>~~(?=\S)(?P<stext>" + inside("sq") + r")(?<=\S)~~)"
    r"|(?P<ital>(?<![\w*])(?P<id>[*_])(?=\S)(?P<itext>" + inside("iq") + r")(?<=\S)(?P=id)(?![\w*]))"
    r"|(?P<esc>\\(?P<echar>[\\`*_{}\[\]()#+\-.!|<>~]))"
    r"|(?P<br> {2,}\n|\\\n)", re.S)


class Page:
    def __init__(self, text_path: Path, figures: Path):
        self.dir, self.figures = text_path.parent, figures
        self.errors, self.ids, self.sections, self.nfig = [], {}, [], 0
        self.title, self.warnings = None, []

    def error(self, line: int, what: str):
        self.errors.append((line, what))

    # ---- inline ----------------------------------------------------------------------------------------

    def inline(self, s: str, line: int) -> str:
        out, at = [], 0
        for m in INLINE.finditer(s):
            out.append(html.escape(characters(s[at:m.start()]), quote=False))
            at = m.end()
            if m.group("code"):
                out.append(f"<code>{html.escape(m.group('ctext').strip() or m.group('ctext'), quote=False)}</code>")
            elif m.group("image"):
                self.error(line, "a picture inside a line of text: give it a paragraph of its own")
            elif m.group("link"):
                url = m.group("lurl")
                if RUNS.match(address(url)):
                    self.error(line, f"a link that is a script or data and no address ({address(url)[:40]}): link to a page or a file, or put it in backticks to show it")
                out.append(f'<a href="{html.escape(url)}">{self.inline(m.group("ltext"), line)}</a>')
            elif m.group("auto"):
                url = characters(m.group("aurl"))
                out.append(f'<a class="url" href="{html.escape(url)}">{html.escape(url.removeprefix("mailto:"), quote=False)}</a>')
            elif m.group("note"):
                self.error(line, f"a footnote ({m.group('note')}): say it in the text, a page has no footnotes")
            elif m.group("tag"):
                self.error(line, f"raw HTML ({m.group('tag')[:30]}): write it as Markdown, or put it in backticks to show it")
            elif m.group("bold"):
                out.append(f"<strong>{self.inline(m.group('btext'), line)}</strong>")
            elif m.group("strike"):
                out.append(f"<del>{self.inline(m.group('stext'), line)}</del>")
            elif m.group("ital"):
                out.append(f"<em>{self.inline(m.group('itext'), line)}</em>")
            elif m.group("nest"):
                tag = "strong" if m.group("two") else "em"
                out.append(f"<{tag}>{self.inline(m.group('ntext'), line)}</{tag}>")
            elif m.group("esc"):
                out.append(html.escape(m.group("echar"), quote=False))
            elif m.group("br"):
                out.append("<br>\n")
        out.append(html.escape(characters(s[at:]), quote=False))
        return "".join(out)

    def prose(self, s: str, line: int) -> str:
        """A paragraph's inline HTML with everything after its first sentence marked, for the skim switch."""
        cut = first_sentence_end(s)
        if cut is None:
            return self.inline(s, line)
        return self.inline(s[:cut], line) + '<span class="rest">' + self.inline(s[cut:], line) + "</span>"

    # ---- blocks ----------------------------------------------------------------------------------------

    def blocks(self, lines: list, base: int, tight=False) -> str:
        """HTML for a run of lines. `base` is the number of the first line in the file."""
        out, i, n = [], 0, len(lines)
        while i < n:
            line = lines[i]
            no = base + i
            if not line.strip():
                i += 1
                continue
            fence = FENCE.match(line)
            if fence:
                j = self.fence_end(lines, i)
                card, i = self.card(None, lines, i, j, base)
                out.append(card)
                continue
            head = re.match(r"(#{1,6})\s+(.*?)(?:\s+#+)?\s*$", line)
            if head:
                out.append(self.heading(len(head.group(1)), head.group(2), no))
                i += 1
                continue
            if re.match(r"\s{0,3}([-*_])(\s*\1){2,}\s*$", line):
                out.append("<hr>")
                i += 1
                continue
            if line.startswith(">"):
                j = i
                while j < n and lines[j].startswith(">"):
                    j += 1
                inner = [re.sub(r"^> ?", "", l) for l in lines[i:j]]
                out.append(f"<blockquote>\n{self.blocks(inner, no)}\n</blockquote>")
                i = j
                continue
            if "|" in line and i + 1 < n and ROW_RULE.match(lines[i + 1]) and "-" in lines[i + 1]:
                j = i + 2
                while j < n and lines[j].strip() and "|" in lines[j]:
                    j += 1
                out.append(self.table(lines[i:j], no))
                i = j
                continue
            if ITEM.match(line):
                j = self.list_end(lines, i)
                out.append(self.list(lines[i:j], no))
                i = j
                continue
            mark = MARK.match(line)
            if mark:
                out.append(self.still(self.figure(mark.group(1), no), no))
                i += 1
                continue
            images = [IMAGE.match(s) for s in re.split(r"(?<=\))\s*(?=!\[)", line.strip())]       # one, or some side by side
            if all(m and "![" not in m.group(1) for m in images):       # with words between them they are part of a sentence
                nxt = next((l for l in lines[i + 1:] if l.strip()), "")
                own = lambda m: MARK.match(nxt) and Path(m.group(2)).name == f"fig-{self.nfig + 1}.svg"
                shown = [self.picture(m.group(1), m.group(2), no) for m in images if not own(m)]
                if shown:
                    out.append(" ".join(shown).replace("</p> <p>", " "))
                i += 1
                continue
            if re.match(r"\s*<(?!https?://|mailto:)[a-zA-Z/!]", line):
                self.error(no, f"raw HTML ({line.strip()[:30]}): write it as Markdown")
                i += 1
                continue
            if re.match(r"( {4,}|\t)\S", line) and (i == 0 or not lines[i - 1].strip()):
                self.error(no, "an indented code block: put the code between ``` lines")
                i += 1
                continue
            j = i + 1
            while j < n and lines[j].strip() and not self.starts_block(lines[j]) and not self.starts_table(lines, j):
                j += 1
            if j < n and re.match(r"\s*(=+|-+)\s*$", lines[j]):
                self.error(base + j, "a line of = or - right under text: put a blank line above a rule, write a heading with #")
            label = codeblock.label_of(line) if j == i + 1 else None
            at = next((k for k in range(j, n) if lines[k].strip()), n)
            said = None if label else codeblock.place_in(lines[j - 1])
            if label and at < n and FENCE.match(lines[at]):
                card, i = self.card((label, line.strip(), no), lines, at, self.fence_end(lines, at), base)
                out.append(card)
                continue
            # two spaces or a backslash at a line end break the line there; any other line end is a space
            para = "".join(l.strip() + ("  \n" if l.endswith("  ") else "\n" if l.endswith("\\") else " ") for l in lines[i:j]).rstrip()
            body = self.prose(para, no)
            if link_row(para):
                body = SEP.sub(r'\1<span class="sep">\2</span>\3', body)
                out.append(f'<span class="links">{body}</span>' if tight else f'<p class="links">{body}</p>')
            else:
                out.append(body if tight else f"<p>{body}</p>")
            i = j
            if said and at < n and FENCE.match(lines[at]):
                card, i = self.card(None, lines, at, self.fence_end(lines, at), base, said)
                out.append(card)
        return "\n".join(pairs(out))

    @staticmethod
    def fence_end(lines: list, i: int) -> int:
        """The index of the line that closes the fence that opens at i."""
        run = FENCE.match(lines[i]).group(1)
        return next((j for j in range(i + 1, len(lines)) if re.match(rf"\s*{run}{run[0]}*\s*$", lines[j])), len(lines))

    def card(self, label, lines: list, i: int, j: int, base: int, said=None):
        """(the code block between the fences at i and j as a card, the index after it and its hints).
        `label` is (what the line above says, that line, its number) or None; `said` a place that the sentence above names."""
        fence, no, n = FENCE.match(lines[i]), base + i, len(lines)
        lang = fence.group(2).lower()
        if lang == "mermaid":
            self.error(no, "a mermaid block: a page shows drawn figures only. Replace it by a `Figure:` line "
                           "and draw it, or keep this text as Markdown")
        if fence.group(3).strip():
            self.error(no, f"words after the language of a code block ({fence.group(3).strip()[:40]}): no reader of the Markdown sees "
                           "them. Put the path on a line of its own above the block")
        indent = len(lines[i]) - len(lines[i].lstrip())
        body = [l[indent:] if l[:indent].strip() == "" else l for l in lines[i + 1:j]]
        if lang not in ("diff", "console", "text", ""):
            body = codeblock.dedent(body)
        at, ties, notes, raw = j + 1, None, [], []
        k = next((k for k in range(at, n) if lines[k].strip()), n)
        first = ITEM.match(lines[k]) if k < n else None
        if first and first.group(2)[0].isdigit() and len(first.group(1)) == indent:
            end = self.list_end(lines, k)
            notes, starts = self.items(lines[k:end])
            raw = [" ".join(l.strip() for l in item) for item in notes]
            ties, wrong = codeblock.tie([item[0] for item in notes], body, lang == "diff")
            if wrong:
                self.error(base + k, wrong)
            heads = [codeblock.SPAN.match(item[0]) for item in notes]
            if not ties and not wrong and all(heads):
                self.warnings.append((base + k, f"every item of the list below the code opens with code, as a hint does, and no line of the "
                                                f"code holds `{heads[0].group(2)}`. Copy the piece letter for letter from its line, or put a "
                                                "sentence between the code and an ordinary list"))
            if ties:
                at = end
                if [t[0] for t in ties] != sorted(t[0] for t in ties):
                    self.warnings.append((base + k, "the hints are not in the order of their lines, and the page shows them in "
                                                    "that order: put the list in the order of the code"))
                notes = [self.blocks(item, base + k + starts[m], tight=len([x for x in item if x.strip()]) == 1 or self.one_para(item))
                         for m, item in enumerate(notes)]
        if lang == "diff" and ties and not any(body[t[0]].startswith(("+", "-")) for t in ties):
            self.warnings.append((base + k, "every hint of this diff is on an unchanged line, and the page dims the lines that "
                                            "changed: put a hint on the line that makes the difference"))
        real = [l for l in body if l.strip() and not codeblock.GAP.match(l)]
        lit = {t[0] for t in (ties or []) + codeblock.also(ties, body, lang)}
        if len(real) >= codeblock.CROWD_LINES and len(lit) > codeblock.CROWD * len(real):
            self.warnings.append((base + k, f"{len(lit)} of the {len(real)} lines are coloured, so the colour no longer says which matter: "
                                            "keep the list to the lines the section rests on"))
        pre, why = codeblock.block(body, lang, label[0] if label else said, ties or [], notes, raw)
        if why and label:
            self.warnings.append((label[2], f"{why}, so the block has no line numbers. Copy the lines the label names, "
                                      "or put a line of three dots where code is left out"))
        if lang == "diff" and not label:
            self.warnings.append((no, "a diff with no path at its head. Put the path on a line of its own right above it, "
                                      "with at most a few words, and the sentence before that"))
        if len(body) > codeblock.LONG:
            self.warnings.append((no, f"a block of {len(body)} lines: nobody reads it through. Keep the lines that a hint or a sentence is "
                                      "about, with a line of three dots for the rest, and link the file. That also answers a request for the whole file"))
        if not label and not ties:
            return pre, at
        head = ""
        if label:
            count = codeblock.counts(body) if lang == "diff" else ""
            said = re.sub(r":(\W*)$", r"\1", label[1])     # the colon leads to the block; at the head of a card it leads nowhere
            head = f'<div class="where{codeblock.verdict(label[0])}"><span>{self.inline(said, label[2])}</span>{count}</div>\n'
        wide = max((len(l) for l in body), default=0)
        return f'<div class="card{" noted" if ties else ""}" style="--w:{wide}">\n{head}{pre}\n</div>', at

    @staticmethod
    def starts_block(line: str) -> bool:
        return bool(FENCE.match(line) or re.match(r"#{1,6}\s", line) or line.startswith(">") or ITEM.match(line)
                    or MARK.match(line) or re.match(r"\s{0,3}([-*_])(\s*\1){2,}\s*$", line))

    @staticmethod
    def starts_table(lines: list, i: int) -> bool:
        """True when the head of a table is at i, right under text. The rule below it has as many cells: a sentence that holds a | is no head."""
        rule = lines[i + 1] if i + 1 < len(lines) else ""
        return "|" in lines[i] and "|" in rule and bool(ROW_RULE.match(rule)) and len(cells(lines[i])) == len(cells(rule))

    def heading(self, level: int, raw: str, line: int) -> str:
        body = self.inline(raw, line)
        words = re.sub(r"<[^>]+>", "", body)
        if level == 1 and self.title is None:
            self.title = html.unescape(words)
            return f"<h1>{body}</h1>"
        slug = re.sub(r"[^\w]+", "-", html.unescape(words).lower()).strip("-") or "section"
        self.ids[slug] = self.ids.get(slug, 0) + 1
        if self.ids[slug] > 1:
            slug = f"{slug}-{self.ids[slug]}"
        if level == 2:
            self.sections.append((slug, words))
        return f'<h{level} id="{slug}">{body}</h{level}>'

    def table(self, rows: list, line: int) -> str:
        align = [(" style=\"text-align:right\"" if c.endswith(":") and not c.startswith(":") else
                  " style=\"text-align:center\"" if c.endswith(":") and c.startswith(":") else "") for c in cells(rows[1])]
        pad = lambda k: align[k] if k < len(align) else ""
        out = ['<div class="scroll"><table>', "<thead><tr>"]
        out += [f"<th{pad(k)}>{self.inline(c, line)}</th>" for k, c in enumerate(cells(rows[0]))]
        out.append("</tr></thead>\n<tbody>")
        for r, row in enumerate(rows[2:]):
            out.append("<tr>" + "".join(f"<td{pad(k)}>{self.inline(c, line + 2 + r)}</td>" for k, c in enumerate(cells(row))) + "</tr>")
        out.append("</tbody></table></div>")
        return "\n".join(out)

    @staticmethod
    def list_end(lines: list, i: int) -> int:
        """The index after the last line of the list that starts at i. Bullets after numbers, or numbers after bullets, are another list."""
        first = ITEM.match(lines[i])
        indent = len(first.group(1))
        item = lambda l: (m := ITEM.match(l)) and len(m.group(1)) == indent and m.group(2)[0].isdigit() == first.group(2)[0].isdigit()
        j = i + 1
        while j < len(lines):
            line = lines[j]
            if not line.strip():
                k = j + 1
                while k < len(lines) and not lines[k].strip():
                    k += 1
                if k < len(lines) and (len(lines[k]) - len(lines[k].lstrip()) > indent or item(lines[k])):
                    j = k
                    continue
                break
            lead = len(line) - len(line.lstrip())
            if lead < indent or (lead == indent and not item(line)):
                break
            j += 1
        return j

    @staticmethod
    def items(lines: list):
        """(the lines of each item of a list without its marker and indent, where each item starts)."""
        indent, items, starts = len(ITEM.match(lines[0]).group(1)), [], []
        for k, l in enumerate(lines):
            m = ITEM.match(l)
            if m and len(m.group(1)) == indent:
                items.append([m.group(3)])
                starts.append(k)
                width = len(l) - len(m.group(3))
            elif items:
                items[-1].append(l[width:] if l[:width].strip() == "" else l.lstrip())
        return items, starts

    def list(self, lines: list, line: int) -> str:
        first = ITEM.match(lines[0])
        ordered = first.group(2)[0].isdigit()
        items, starts = self.items(lines)
        tag = "ol" if ordered else "ul"
        start = first.group(2)[:-1]
        open_tag = f'<ol start="{start}">' if ordered and start != "1" else f"<{tag}>"
        body = "\n".join(f"<li>{self.blocks(item, line + starts[k], tight=len([x for x in item if x.strip()]) == 1 or self.one_para(item))}</li>"
                         for k, item in enumerate(items))
        return f"{open_tag}\n{body}\n</{tag}>"

    def one_para(self, item: list) -> bool:
        """True when an item is one paragraph, alone or followed only by a nested list."""
        rest = [l for l in item[1:] if l.strip()]
        return bool(rest) and (ITEM.match(rest[0]) is not None) and "" not in item[:item.index(rest[0])] if rest else True

    def figure(self, raw: str, line: int) -> str:
        self.nfig += 1
        fid = f"fig-{self.nfig}"
        path = self.figures / f"{fid}.svg"
        if not path.exists():
            self.error(line, f"the mark has no figure: {path} is not there. Draw it, or take the mark out")
            return ""
        svg = TOKENS.sub("", re.sub(r"<\?xml[^>]*\?>", "", path.read_text())).strip()
        root = ROOT.search(svg)
        box = re.search(r"viewBox=[\"']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)", root.group(0)) if root else None
        if not box:
            self.error(line, f"{path.name} is no figure file: its root has no viewBox")
            return ""
        width = float(box.group(1))
        tag = re.sub(r"\s(?:width|height|style)=(\"[^\"]*\"|'[^']*')", "", root.group(0))
        tag = tag[:-1].rstrip() + f' style="{own_look(root.group(0))}max-width:{width:g}px;min-width:{width * SHRINK:g}px">'
        svg = svg[:root.start()] + tag + svg[root.end():]
        return f'<figure>\n<figcaption>{self.inline(raw, line)}</figcaption>\n<div class="fig">{own_names(svg, fid)}</div>\n</figure>'

    def still(self, made: str, line: int) -> str:
        """A figure just as it goes into the page, or nothing when it could run or fetch there: `figures.py check` may never have seen it."""
        svg = re.search(r'<div class="fig">(.*)</div>', made, re.S)
        found = unsafe(svg.group(1)) if svg else []
        for what in found:
            self.error(line, f"fig-{self.nfig}.svg holds {what}: a page shows no figure that could run something or fetch a file. Take it out")
        return "" if found else made

    def picture(self, alt: str, src: str, line: int) -> str:
        if re.match(r"[a-zA-Z][\w+.-]*:", src):
            self.error(line, f"a picture from the web ({src[:50]}): the page asks the network for nothing; save it beside the text")
            return ""
        path = (self.dir / src).resolve()
        kind = MIME.get(path.suffix.lower())
        if not path.is_file() or not kind:
            self.error(line, f"the picture {src} is not a file this page can carry (png, jpg, gif, webp, svg)")
            return ""
        data = base64.b64encode(path.read_bytes()).decode()
        return f'<p><img alt="{html.escape(plain(alt))}" src="data:{kind};base64,{data}"></p>'


def cells(row: str) -> list:
    row = row.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]


def pairs(blocks: list) -> list:
    """Two labelled code blocks with no hints, one right after the other, become one pair: side by side where both fit."""
    out = []
    for b in blocks:
        wide = re.match(r'<div class="card" style="--w:(\d+)">\n<div class="where[ a-z]*">', b)
        last = re.match(r'<div class="card" style="--w:(\d+)">\n<div class="where[ a-z]*">', out[-1]) if out else None
        if wide and last:
            out[-1] = f'<div class="pair" style="--w:{max(int(wide.group(1)), int(last.group(1)))}">\n{out[-1]}\n{b}\n</div>'
        else:
            out.append(b)
    return out


def own_look(root: str) -> str:
    """The style on a figure's root without a size or a place, which the page gives it: its labels are drawn for that font and that size."""
    style = re.search(r"\sstyle=(\"[^\"]*\"|'[^']*')", root)
    rules = re.findall(r"(?:[^;\"'(]|\"[^\"]*\"|'[^']*'|\([^)]*\))+", html.unescape(style.group(1)[1:-1])) if style else []
    layout = r"(?i)\s*(?:(?:(?:min|max)-)?(?:width|height)|position|inset|top|right|bottom|left|display|float|flex|margin)\b"
    return "".join(html.escape(r.strip()) + ";" for r in rules if r.strip() and not re.match(layout, r))


def plain(md: str) -> str:
    md = characters(md)
    md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(rf"(`+).+?\1|(\*\*|__)({inside('q')})\2", lambda m: m[3] or m[0], md)   # the marks go, those in code stay
    md = re.sub(r"`+([^`]*)`+", r"\1", md)
    return " ".join(md.split())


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


def link_row(md: str) -> bool:
    """True when a paragraph or an item is mostly links: a list of sources, say. Its links are then shown as chips."""
    inside, n = [], 0
    for m in INLINE.finditer(md):
        if m.group("link") or m.group("auto"):
            n += 1
            inside += re.findall(r"[^\W_]+", plain(m.group("ltext") or m.group("aurl")))
    if n < ROW_LINKS:
        return False
    return len(inside) >= ROW_SHARE * len(re.findall(r"[^\W_]+", plain(md)))


def characters(md: str, shown=str) -> str:
    """The text with each `&nbsp;`, `&lt;` or `&#169;` as the character it stands for, as GitHub shows it. In code, after a backslash,
    without its semicolon or with a name that HTML does not know it is only letters. `shown` may put something else for the character."""
    def one(m):
        if not m[3] or not (m[3][0] == "#" or m[3] in html.entities.html5):
            return m[0]
        return m[0][1:] if m[2] else shown(html.unescape(m[0]))
    return re.sub(r"(?s)(`+).+?\1|(\\?)&(#\d{1,7};|#[xX][\da-fA-F]{1,6};|\w+;)", one, md)


def first_sentence_end(s: str):
    """The index where a paragraph's first sentence ends, when more follows and no code, link or bold is cut."""
    for m in re.finditer(r"[.!?][\"')\]*_]*(?=\s)", s):
        end = m.end()
        head, tail = s[:end], s[end:]
        if not tail.strip() or ABBREV.search(s[:m.start() + 1]) or tail.lstrip()[:1].islower():
            continue
        if head.count("`") % 2:
            continue
        head = re.sub(r"(`+).+?\1", "", head)       # a star or a bracket inside code opens nothing
        if head.count("**") % 2 or head.count("__") % 2 or head.count("[") != head.count("]") \
                or head.count("(") != head.count(")") or len(re.findall(r"(?<![\w*])[*_](?=\S)|(?<=\S)[*_](?![\w*])", re.sub(r"\*\*|__", "", head))) % 2:
            continue
        return end
    return None


def strip_front(text: str):
    """(the lines of the text, how many lines of settings were taken off the top)."""
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[i + 1:], i + 1
    return lines, 0


def own_names(svg: str, fid: str) -> str:
    """The figure with its id before each of its class names, in its shapes and in its styles: a rule of the page for `.bar` then passes over its `bar`."""
    name, used = r"-?[^\W\d][\w-]*", set()

    def shape(tag):
        def names(m):
            used.update(m[3].split())
            return m[1] + m[2] + " ".join(re.sub(rf"^(?={name}$)", f"{fid}-", n) for n in m[3].split()) + m[2]
        return re.sub(r"(\sclass=)([\"'])(.*?)\2", names, tag[0], flags=re.S)

    def style(m):
        rule = lambda sel: re.sub(rf"\.({name})", lambda n: f".{fid}-{n[1]}" if n[1] in used else n[0], sel[0])
        return m[1] + re.sub(r"[^{}]+(?=\{)", rule, m[2]) + m[3]
    svg = re.sub(r"<[a-zA-Z](?:[^>\"']|\"[^\"]*\"|'[^']*')*>", shape, svg)
    return re.sub(r"(<style\b[^>]*>)(.*?)(</style>)", style, svg, flags=re.S)


def token_css() -> str:
    """The tokens for a light screen, a dark one, and the reader's own choice in the bar."""
    css = re.sub(r"/\*.*?\*/", "", (HERE.parent / "assets" / "tokens.css").read_text(), flags=re.S).strip()
    light, dark = css.split("@media", 1)
    dark = re.search(r":root\s*\{(.*?)\}", dark, re.S).group(1).strip()
    dark = "\n".join("    " + d.strip() for d in dark.split("\n"))
    return (light.strip() + "\n"
            ':root[data-theme="dark"] {\n' + dark + "\n}\n"
            '@media (prefers-color-scheme: dark) {\n:root:not([data-theme="light"]) {\n' + dark + "\n}\n}")


STOP = re.compile(r'<h([23]) id="([^"]+)">(\d+)\. (.*?)</h\1>')
MIN_STOPS = 3


def walk(body: str) -> str:
    """The page with the way through a walk drawn in. A walk is a run of headings of one level numbered 1, 2, 3 and on,
    most of them with code: its stops are listed before the first, and the number of each says of how many (2/5)."""
    for level in "23":
        heads = [m for m in STOP.finditer(body) if m.group(1) == level]
        if len(heads) < MIN_STOPS or [int(m.group(3)) for m in heads] != list(range(1, len(heads) + 1)):
            continue
        ends = [m.start() for m in heads[1:]] + [len(body)]
        if 2 * sum("<pre" in body[m.end():end] for m, end in zip(heads, ends)) <= len(heads):
            continue
        items = []
        for m in heads:
            name = re.sub(r"</?a\b[^>]*>", "", m.group(4))       # a link cannot stand in a link
            items.append(f'<li><a href="#{m.group(2)}">{name}</a></li>')
        listed = f'<nav class="stops" data-chrome aria-label="The stops of this walk"><ol>{"".join(items)}</ol></nav>\n'
        first = heads[0].start()
        after = STOP.sub(lambda m: m.group(0) if m.group(1) != level else
                         f'<h{level} id="{m.group(2)}"><span class="nth" data-of="/{len(heads)}">{m.group(3)}</span>'
                         f'<span class="dot">.</span> {m.group(4)}</h{level}>', body[first:])
        return body[:first] + listed + after
    return body


def code_css() -> str:
    """The look of the code cards, shared with the pages of render-presentation."""
    return (HERE.parent / "assets" / "code.css").read_text().strip()


def code_js() -> str:
    """What puts the tip of a hint's bubble under its piece of code, shared with render-presentation too."""
    return (HERE.parent / "assets" / "code.js").read_text().strip()


def render(text_path: Path, figures: Path = None, title: str = None):
    """(the page as a string or None, the page's Page with errors, sections and figure count)."""
    figures = figures or text_path.parent / "figures" / text_path.stem
    page = Page(text_path, figures)
    lines, skipped = strip_front(text_path.read_text())
    body = page.blocks(lines, skipped + 1)
    if page.title is None:
        if title:
            page.title = title
            body = f"<h1>{html.escape(title, quote=False)}</h1>\n" + body
        else:
            page.error(1, "the text has no `# ` title: give one with --title")
    if page.errors:
        return None, page
    toc = "\n".join(f'    <a href="#{slug}">{words}</a>' for slug, words in page.sections)
    out = (HERE.parent / "assets" / "page.html").read_text()
    for key, value in (("{{title}}", html.escape(page.title, quote=False)), ("{{tokens}}", token_css()), ("{{code}}", code_css()), ("{{codejs}}", code_js()),
                       ("{{toc}}", toc), ("{{body}}", walk(body))):
        out = out.replace(key, value, 1)
    return out, page


def in_the_way(target: Path) -> str:
    """Why the page cannot go to `target`, or "": a file with something in it is there, and neither this script nor present.py wrote it.
    Their pages mark the bar with data-chrome, and have since the first version."""
    there = target.read_bytes() if target.is_file() else b""
    if not there.strip() or b" data-chrome" in there:
        return ""
    return f"{target} is there already and these skills did not write it: give the new page another name with -o. That file goes only when its owner says so"


def plural(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="the page to write; the text's name with .html by default")
    ap.add_argument("--title", help="the title, for a text with no `# ` heading")
    ap.add_argument("--figures", type=Path, help="the figures folder, if not figures/<name of the text>/ beside the text")
    a = ap.parse_args(argv)
    if not a.text.is_file():
        print(f"no such file: {a.text}")
        return 2
    out, page = render(a.text, a.figures, a.title)
    if out is None:
        for line, what in sorted(page.errors):
            print(f"ERROR line {line}: {what}")
        print(f"FIX: {plural(len(page.errors), 'problem')}. No page was written.")
        return 1
    target = a.out or a.text.with_suffix(".html")
    why = in_the_way(target)
    if why:
        print(f"ERROR {why}\nFIX: 1 problem. No page was written.")
        return 1
    target.write_text(out)
    for line, what in page.warnings:
        print(f"WARN line {line}: {what}")
    print(target)
    print(f"Page written: {plural(len(page.sections), 'section')}, {plural(page.nfig, 'figure')}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
