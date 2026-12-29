"""The code cards of a page. render.py calls card() for each fenced block; nothing here is run alone.

The text stays plain Markdown. What makes a card more than a box:

  a label      one short line right above the block that names it: a path with its lines (`src/a.py:12-20`), as code or
               as a link, or a word or two that end with a colon (Before:). It becomes the head of the card, and the
               lines of the path number the code.
               With no label, a path with lines at the end of the sentence above (... in `src/a.py:12-20`:) numbers them too.
  hints        a numbered list right below the block, each item opening with a piece of code copied from the line it is
               about: 1. `retries = 3` caps the attempts. The piece must stand on one line of the block, else it is refused.
               An item that is the piece alone colours its line and draws no bubble: the line matters and needs no explaining.
               The page shows each hint in a bubble under its line whose tip touches the piece, and never cuts the piece off.
  ```diff      lines that start with + or - are tinted and counted; an @@ line numbers them. Where a line was replaced by
               one like it, the words that differ stand out.
  ```console   lines that start with "$ " are what was typed, the rest is what came back.
  a pair       two labelled blocks, one right after the other, stand side by side where both fit. A label that opens with
               Avoid or Prefer (or a word of VERDICT) gets a cross or a check.

The indent that all lines of a block share is not shown. A line that is only dots (..., # ..., // ...) marks code left out. It has no number.
"""
import difflib
import html
import re

SPAN = re.compile(r"(?:\*\*)?(`+)\s?(.+?)\s?\1")
PATH = re.compile(r"[\w@~.+-]*(?:/[\w@.+-]+)*/?[\w@.+-]*\.\w+|[\w@~.+-]+(?:/[\w@.+-]+)+|Dockerfile|Makefile|Jenkinsfile")
LINES = re.compile(r"(?::|#L|\blines?\s+)(\d+(?:\s*(?:-|–|to)\s*L?\d+)?(?:,\s*\d+(?:\s*(?:-|–|to)\s*L?\d+)?)*)")
GAP = re.compile(r"\s*(?:#|//|--|/\*|<!--)?\s*(?:\.\.\.|…|⋯)\s*(?:\*/|-->)?\s*$")
CROWD, CROWD_LINES = 0.5, 8     # more than this share of the lines coloured, in a block of this many, is warned of
LONG = 40               # a block of more lines is warned of
LABEL_WORDS = 4         # a label holds at most this many words beside its path and its lines
PATH_WORDS = 6          # and this many when it opens with a path and ends with a colon
ALIKE = 0.5             # two lines of a diff at least this alike are one line changed, and their words are compared
VERDICT = {"avoid": "no", "wrong": "no", "bad": "no", "don": "no", "do not": "no", "prefer": "yes", "right": "yes", "good": "yes", "do": "yes"}

LANGS = {"py": "python", "python3": "python", "js": "js", "javascript": "js", "mjs": "js", "cjs": "js", "jsx": "js", "ts": "js",
         "typescript": "js", "tsx": "js", "vue": "js", "sh": "sh", "bash": "sh", "zsh": "sh", "shell": "sh", "yml": "yaml",
         "rb": "ruby", "rs": "rust", "golang": "go", "kt": "java", "kotlin": "java", "cs": "java", "csharp": "java", "swift": "java",
         "c": "java", "cpp": "java", "h": "java", "jsonc": "json", "json5": "json", "toml": "yaml", "ini": "yaml", "scss": "css"}
WORDS = {
    "python": "and as assert async await break class continue def del elif else except finally for from global if import in is "
              "lambda nonlocal not or pass raise return try while with yield match case None True False self",
    "js": "async await break case catch class const continue default delete do else enum export extends finally for from function if "
          "implements import in instanceof interface let new null of private public readonly return static super switch this throw try "
          "type typeof undefined var void while yield true false",
    "sh": "if then else elif fi for while until do done case esac in function return exit local export set shift trap",
    "sql": "select from where group order by having join left right inner outer full on as and or not in is null insert into values "
           "update set delete create table index view with union all distinct limit offset case when then else end desc asc count sum",
    "go": "break case chan const continue default defer else fallthrough for func go goto if import interface map package range return "
          "select struct switch type var nil true false",
    "rust": "as async await break const continue crate else enum extern false fn for if impl in let loop match mod move mut pub ref "
            "return self Self static struct super trait true type unsafe use where while",
    "java": "abstract boolean break case catch class const continue data default do double else enum extends final finally float for fun "
            "func guard if implements import in int interface internal let long new null override package private protected public return "
            "sealed static string struct super suspend switch this throw throws try using val var void when while true false nil",
    "ruby": "begin break case class def do else elsif end ensure false for if in module next nil not or and redo rescue retry return self "
            "super then true unless until when while yield require",
    "yaml": "true false null yes no", "json": "true false null", "css": "",
}
HASH = {"python", "sh", "ruby", "yaml"}
SLASH = {"js", "go", "rust", "java", "css", "json"}


def lexer(lang: str):
    """What finds the parts of a language that get a colour: comments, strings, numbers, keywords, and names that are called or set."""
    lang = LANGS.get(lang, lang)
    if lang not in WORDS:
        return None
    parts = []
    if lang == "python":
        parts.append(r"(?P<s3>[rbfuRBFU]{0,2}(?:\"\"\"[\s\S]*?(?:\"\"\"|\Z)|'''[\s\S]*?(?:'''|\Z)))")
    if lang in HASH:
        parts.append(r"(?P<c1>(?:(?<=\s)|(?<![^\n]))#[^\n]*)")
    if lang in SLASH:
        parts.append(r"(?P<c2>/\*[\s\S]*?(?:\*/|\Z)" + (r")" if lang == "css" else r"|(?<!:)//[^\n]*)"))
    if lang == "sql":
        parts.append(r"(?P<c3>--[^\n]*)")
    parts.append(r"(?P<s>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'" + (r"|`(?:\\.|[^`\\])*`" if lang in ("js", "go") else "") + ")")
    if lang == "json":
        parts.insert(0, r"(?P<k1>\"(?:\\.|[^\"\\\n])*\"(?=\s*:))")
    if lang in ("yaml", "css"):
        parts.append(r"(?P<k2>(?:(?<![^\n])|(?<=[\s{;]))[\w.-]+(?=\s*[:=](?:\s|$)))")
    parts.append(r"(?P<n>(?<![\w.])\d[\w.]*)")
    if WORDS[lang]:
        parts.append(r"(?P<k>(?<![\w$.-])(?:" + "|".join(WORDS[lang].split()) + r")(?![\w-]))")
    if lang not in ("yaml", "json"):
        parts.append(r"(?P<f>(?<![\w$])[A-Za-z_$][\w$]*(?=\())")
    return re.compile("|".join(parts), re.M | (re.I if lang == "sql" else 0))


def paint(code: str, lang: str) -> list:
    """The spans of `code` that have a colour: (start, end, c | s | n | k | f)."""
    lex = lexer(lang)
    return [(m.start(), m.end(), m.lastgroup[0]) for m in lex.finditer(code)] if lex else []


def label_of(line: str):
    """What a line above a block says of it: {lines: [(12, 20)], ext, words}, or None when it is an ordinary sentence."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line.strip())
    if not text or text.startswith(("#", ">", "|", "-", "*  ", "Figure:")):
        return None
    bare = text.replace("*", "").replace("`", "")
    path = next((m for m in PATH.finditer(bare) if re.search(r"[A-Za-z]", m.group(0))), None)
    rows = LINES.search(bare, path.end() if path else 0)
    rest = bare
    if rows and path:
        rest = rest[:rows.start()] + " " + rest[rows.end():]
    if path:
        rest = rest[:path.start()] + " " + rest[path.end():]
    words = re.findall(r"[^\W_]+", rest)
    most = PATH_WORDS if path and not bare[:path.start()].strip() and bare.rstrip().endswith(":") else LABEL_WORDS
    if len(words) > most or not (path or bare.rstrip().endswith(":")) or re.search(r"[.!?]\s", rest):
        return None
    spans = []
    if rows and path:
        for part in rows.group(1).split(","):
            ends = [int(x) for x in re.findall(r"\d+", part)]
            spans.append((ends[0], ends[-1]))
    name = path.group(0) if path else ""
    return {"lines": spans, "ext": name.rsplit(".", 1)[-1].lower() if "." in name else "", "words": words}


def place_in(sentence: str):
    """The place that a sentence ending in a colon names last (... in `src/a.py:12-20`:), as a label without a head, or None."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", sentence).replace("`", "").replace("*", "").rstrip()
    m = re.search(r"([\w@~.+/-]+(?::|#L)\d+(?:(?:-|–)L?\d+)?)\)?:$", text)
    return label_of(f"`{m.group(1)}`") if m else None


def dedent(body: list) -> list:
    """The lines without the indent they all share: an excerpt from deep inside a function keeps its shape and its width."""
    cut = min((len(l) - len(l.lstrip(" ")) for l in body if l.strip() and not GAP.match(l)), default=0)
    return [l[min(cut, len(l) - len(l.lstrip(" "))):] for l in body]


def numbers(body: list, label, kind: str):
    """(the number of each line or None, why the lines of the label were not used or "")."""
    if kind == "diff":
        out, old, new = [], None, None
        for line in body:
            at = re.match(r"@@+ -(\d+)(?:,\d+)? \+(\d+)", line)
            if at:
                old, new = int(at.group(1)), int(at.group(2))
                out.append(None)
            elif new is None or line.startswith("\\"):
                out.append(None)
            elif line.startswith("-"):
                out.append(old)
                old += 1
            elif line.startswith("+"):
                out.append(new)
                new += 1
            else:
                out.append(new)
                old, new = old + 1, new + 1
        return out, ""
    spans = label["lines"] if label else []
    none = [None] * len(body)
    if not spans or kind == "console":
        return none, ""
    parts, k = [[]], 0
    for i, line in enumerate(body):
        if GAP.match(line):
            parts.append([])
        else:
            parts[-1].append(i)
    parts = [p for p in parts if p]
    if len(spans) == 1 and len(parts) == 1 and spans[0][0] == spans[0][1]:
        spans = [(spans[0][0], spans[0][0] + len(parts[0]) - 1)]        # a.py:12 above a block: it starts there
    said = ", ".join(f"{a}-{b}" for a, b in spans)
    if len(spans) == 1 and len(parts) > 1:
        a, b = spans[0]
        if sum(map(len, parts)) > b - a + 1:
            return none, f"the label says lines {said} and the block shows {sum(map(len, parts))} lines"
        for i in parts[0]:
            none[i] = a + i - parts[0][0]
        for k, i in enumerate(reversed(parts[-1])):
            none[i] = b - k
        return none, ""
    if len(spans) != len(parts) or any(b - a + 1 != len(p) for (a, b), p in zip(spans, parts)):
        return none, f"the label says lines {said} and the block shows {' and '.join(str(len(p)) for p in parts)}"
    for (a, _), p in zip(spans, parts):
        for k, i in enumerate(p):
            none[i] = a + k
    return none, ""


def tie(items: list, body: list, diff=False):
    """Where each hint lands: ([(line index, start, end)], None), (None, None) for an ordinary list, or (None, what is wrong).
    `items` are the first lines of a numbered list below the block. In a `diff`, a piece that was added on several lines is
    one change made several times: the hint goes to the first of them after the hint before it."""
    pieces = [m.group(2) if (m := SPAN.match(i)) else None for i in items]
    found = [[(k, l.find(p)) for k, l in enumerate(body) if p in l] if p else [] for p in pieces]
    if not any(found):
        return None, None
    out, after = [], -1
    for n, (piece, at) in enumerate(zip(pieces, found), 1):
        if piece is None:
            return None, (f"item {n} of the list below the code does not open with a piece of it in backticks, and others do. Open each "
                          "hint with code copied from its line, or put a sentence between the code and an ordinary list")
        if not at:
            return None, f"hint {n} opens with `{piece}`, and no line of the code holds that. Copy the piece letter for letter"
        if diff and len(at) > 1:
            at = [x for x in at if body[x[0]].startswith("+") and x[0] > after][:1] or at
        if len(at) > 1:
            whole = [x for x in at if body[x[0]].strip().lstrip("+-$ ") == piece.strip()]
            later = [x for x in whole if x[0] > after]
            if len(whole) != 1 and not (len(whole) == len(at) and later):
                rows = ", ".join(str(k + 1) for k, _ in at[:4])
                return None, f"hint {n} opens with `{piece}`, which stands on {len(at)} lines of the block ({rows}). Copy more of the line it is about"
            at = whole if len(whole) == 1 else later
        k, start = at[0]
        out.append((k, start, start + len(piece)))
        after = k
    return out, None


def changed(body: list) -> dict:
    """{line index: [(start, end)]}: in a diff, what differs between a line taken out and the line that took its place."""
    out, i = {}, 0
    while i < len(body):
        a = i
        while i < len(body) and body[i].startswith("-") and not body[i].startswith("--- "):
            i += 1
        b = i
        while i < len(body) and body[i].startswith("+") and not body[i].startswith("+++ "):
            i += 1
        if b - a and b - a == i - b:
            for old, new in zip(range(a, b), range(b, i)):
                words = [re.findall(r"\w+|\s+|[=!<>+*/%&|^-]+|[^\w\s]", body[k][1:]) for k in (old, new)]
                same = difflib.SequenceMatcher(None, *words, autojunk=False)
                if same.ratio() < ALIKE:
                    continue
                for tag, a1, a2, b1, b2 in same.get_opcodes():
                    for k, w, x, y in ((old, words[0], a1, a2), (new, words[1], b1, b2)):
                        if tag != "equal" and "".join(w[x:y]).strip():
                            start = 1 + len("".join(w[:x]))
                            out.setdefault(k, []).append((start, start + len("".join(w[x:y]))))
        i = max(i, a + 1)
    return out


def verdict(label) -> str:
    """" yes" or " no" for the head of a card whose label judges its code (Prefer:, Avoid:), else ""."""
    first = " ".join(label["words"][:2]).lower()       # two words, so that `Do not` is not read as `Do`
    said = VERDICT.get(first) or VERDICT.get(first.split()[0]) if first and not label["ext"] else None
    return f" {said}" if said else ""


def bare(item: str) -> bool:
    """Whether an item of the list is a piece of code and nothing else."""
    m = SPAN.match(item.strip())
    return bool(m) and not item.strip()[m.end():].strip("*.:;, ")


def twins(ties: list, body: list) -> list:
    """The other places of a diff that hold the change a hint is about: [(line index, start, end)]. One change, coloured everywhere.
    A line holds it when the hinted piece was added there too, or when its changed words are among those of the hinted line."""
    taken, out = {t[0] for t in ties}, []
    news = {i: [(body[i][a:b].strip(" ,"), a, b) for a, b in at] for i, at in changed(body).items() if body[i].startswith("+")}
    for k, start, end in ties:
        if not body[k].startswith("+"):
            continue
        piece, mine = body[k][start:end], {w for w, a, b in news.get(k, []) if a < end and b > start}
        for i, line in enumerate(body):
            if i in taken or not line.startswith("+") or line.startswith("+++ "):
                continue
            if piece in line:
                at = (line.find(piece), line.find(piece) + len(piece))
            elif news.get(i) and {w for w, _, _ in news[i]} <= mine:
                at = (news[i][0][1], news[i][-1][2])
            else:
                continue
            out.append((i, *at))
            taken.add(i)
    return out


def openers(ties: list, body: list, lang: str) -> list:
    """The lines that open a call or a list whose hinted part stands on a later line: [line index]. A part is not read without them.
    The body of a function or of a block is no part: only ( and [ count, and a line that ends by opening a body is passed over."""
    if LANGS.get(lang, lang) not in WORDS or LANGS.get(lang, lang) in ("yaml", "json", "css"):
        return []
    code = "\n".join(body)
    for a, b, c in sorted(paint(code, lang), reverse=True):
        if c in "cs":
            code = code[:a] + re.sub(r"[^\n]", " ", code[a:b]) + code[b:]
    open_at, stack, taken = [], [], {t[0] for t in ties}
    for i, line in enumerate(code.split("\n")):
        open_at.append(sorted(set(stack)))
        for ch in line:
            if ch in "([":
                stack.append(i)
            elif ch in ")]" and stack:
                stack.pop()
    lines = code.split("\n")
    return sorted({k for t in ties for k in open_at[t[0]] if k not in taken and not re.search(r"(?:=>|\))\s*\{\s*$", lines[k])})


def also(ties: list, body: list, lang: str) -> list:
    """The places that are coloured with the hinted ones, without an item of their own: [(line index, start, end)]."""
    if not ties:
        return []
    return twins(ties, body) if lang == "diff" else [(k, 0, 0) for k in openers(ties, body, lang)]


def line_html(text: str, base: int, spans: list, hits: list, news=()) -> str:
    """One line of code with its colours, the pieces that hints point at and, in a diff, the words that changed (`news`).
    `spans` are places in the whole block."""
    cuts = {0, len(text)}
    near = [(max(a - base, 0), min(b - base, len(text)), c) for a, b, c in spans if a - base < len(text) and b - base > 0]
    for a, b, *_ in near + hits + list(news):
        cuts |= {a, b}
    cuts, out, within = sorted(cuts), [], False
    for a, b in zip(cuts, cuts[1:]):
        hit = any(x <= a and b <= y for x, y in hits)
        if hit != within:       # the piece is one element whatever stands in it: the tip of the bubble is placed by its box
            out.append('<span class="hit">' if hit else "</span>")
            within = hit
        cls = [c for x, y, c in near if x <= a and b <= y][:1] + ["new" for x, y in news if x <= a and b <= y][:1]
        piece = html.escape(text[a:b], quote=False)
        out.append(f'<span class="{" ".join(cls)}">{piece}</span>' if cls else piece)
    return "".join(out) + ("</span>" if within else "")


def block(body: list, lang: str, label, ties: list, notes: list, raw: list):
    """(the block as HTML with each note right under its line, why its lines have no numbers or "").
    `raw` are the first lines of the notes as written. A note that is its piece alone is hidden: its line is coloured, and that is all."""
    kind = "diff" if lang == "diff" else "console" if lang in ("console", "shell-session") else "code"
    nums, why = numbers(body, label, kind)
    code = "\n".join(body)
    if kind == "code":
        spans = paint(code, lang)
    elif kind == "diff" and label and label["ext"]:
        spans, at = [], 0
        for line in body:
            if line[:1] in "+- ":
                spans += [(a + at + 1, b + at + 1, c) for a, b, c in paint(line[1:], label["ext"])]
            at += len(line) + 1
    else:
        spans = []
    news = changed(body) if kind == "diff" else {}
    marks = ties + also(ties, body, lang)
    out, at = [], 0
    for i, line in enumerate(body):
        cls = ["l"]
        if kind == "diff":
            head = line.startswith(("diff ", "index ", "--- ", "+++ ", "@@"))
            cls += ["meta"] if head else ["add"] if line.startswith("+") else ["del"] if line.startswith("-") else []
        elif kind == "console":
            cls += ["cmd"] if line.startswith("$ ") else ["out"]
        if GAP.match(line):
            cls.append("gap")
        here = [n for n, t in enumerate(ties, 1) if t[0] == i]
        lit = any(t[0] == i for t in marks)
        if lit:
            cls.append("on")
        gutter = f' data-n="{nums[i]}"' if nums[i] is not None else ""
        shown = line_html(line, at, spans if lit else [s for s in spans if s[2] == "c"], [(t[1], t[2]) for t in marks if t[0] == i and t[2]], news.get(i, ()))
        if kind == "diff" and nums[i] is None:
            shown = re.sub(r"^(@@+ .*? @@+)", r'<span class="at"><span>\1</span></span>', shown)
        indent = len(line) - len(line.lstrip())
        out.append(f'<span class="{" ".join(cls)}"><span class="g"{gutter}></span><span class="t" style="--i:{indent}">{shown}</span></span>')
        out += [f'<div class="note" data-h="{n}" style="--at:{ties[n - 1][1]}"{" hidden" if bare(raw[n - 1]) else ""}>{notes[n - 1]}</div>' for n in here]
        at += len(line) + 1
    flags = [c for c, on in (("numbered", any(n is not None for n in nums)), ("hinted", bool(ties)), (kind, kind != "code")) if on]
    cls = f' class="{" ".join(flags)}"' if flags else ""
    return f"<pre{cls}><code>" + "\n".join(out) + "</code></pre>", why


def counts(body: list) -> str:
    """The +3 and -2 at the head of a diff, as attributes: they are drawn and are no words of the page."""
    plus = sum(l.startswith("+") and not l.startswith("+++ ") for l in body)
    minus = sum(l.startswith("-") and not l.startswith("--- ") for l in body)
    return f'<span class="delta" data-add="+{plus}" data-del="−{minus}"></span>'
