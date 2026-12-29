"""Run a skill's script the way a session does: as a command, in a folder of its own."""
import re
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"


# Drawings that run a script or ask the web for a file once they stand in a page: (put into the root tag, put before </svg>, what is named).
# Each kind did so in Chromium, but for the data: link and the url( of a style.
LIVE = (
    (' onload="alert(1)"', "", "onload="),
    ("", '<g onClick="alert(1)"/>', "onClick="),
    ("", "<SCRIPT>alert(1)</SCRIPT>", "<SCRIPT>"),
    ("", '<foreignObject width="9" height="9"><iframe src="x.html"/></foreignObject>', "<iframe>"),
    ("", '<a xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="javascript:alert(1)"/>', 'href="javascript:'),
    ("", '<a href=" Java&#x9;Script&#58;alert(1)"/>', "href="),
    ("", '<a href="data:text/html,x"/>', 'href="data:'),
    ("", '<a><set attributeName="href" to="javascript:alert(1)"/></a>', 'attributeName="href"'),
    ("", '<image href="https://a.example/x.png"/>', 'href="https:'),
    ("", "<style>@\\69mport 'https://a.example/x.css';</style>", "@import"),
    ("", '<rect style="fill:URL(//a.example/x.svg#a)"/>', "URL(//"),
    ("", "<!--><script>alert(1)</script>-->", "a comment"),            # XML reads one comment here, a page ends it at the first >
    ("", "<?x ><script>alert(1)</script>?>", "<?x"),
    (""" a=" width='" b=' c=" onload=alert(1) '""", "", ""),            # cutting `width` out of the root by its quotes frees the onload
)
# Drawings that do nothing of the kind.
STILL = ('<a href="https://a.example/doc"/>', '<a href="notes.md#on"/>', "<!-- edges: a -> b --><!---->", '<rect fill="url( #g )"/><linearGradient id="g"/>',
         '<image href="data:image/png;base64,iVBORw0KGgo="/>', '<circle r="2"><animate attributeName="r" values="1;2"/></circle>',
         "<style><![CDATA[ @media print { rect { fill: #000 } } ]]></style>", '<text aria-label="on javascript: links, url(https://a.example)">on</text>',
         '<sodipodi:namedview xmlns:sodipodi="http://a.example/ns" on="1"/>', "<text>R&amp;D, &lt;script&gt;, &#8594;</text>", '<filter><feGaussianBlur/></filter>')


def run(script: str, *args, cwd=None, stdin=None):
    """(exit code, what it printed) of `python3 skills/<script> args`."""
    done = subprocess.run([sys.executable, str(SKILLS / script), *map(str, args)], cwd=cwd, input=stdin,
                          capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def twins(style: str) -> str:
    """A figure that uses each class name of a page's style, alone and all together, beside the same shapes with other names.
    Its own rule for `bar` has to hold."""
    names = sorted(set(re.findall(r"\.([a-zA-Z][\w-]*)", re.sub(r"/\*.*?\*/|\{[^{}]*\}", " ", style, flags=re.S))))
    shape = lambda c: (f'<g class="{c}"><g class="{c}"><g class="{c}"><rect class="{c}" width="40" height="20"/><text class="{c}" y="9" font-size="12" fill="red">x</text>'
                       f'<svg class="{c}" width="20" height="20"><rect class="{c}" width="9" height="9"/></svg></g></g></g>')
    sets = [[n] for n in names] + [names, [n for n in names if n not in ("numbered", "hinted")]]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 120" data-own=""><style>.bar { stroke: rgb(1, 2, 3); }</style>'
            + "".join(f'<g data-of="{s[0] if len(s) == 1 else "all names"}">{shape(" ".join(s))}{shape("bar mine" if "bar" in s else "mine")}</g>' for s in sets) + "</svg>")


def touched(page_path, *states):
    """(how many pairs of `twins` were compared, a line for each look in which the two differ) on a phone, on a wide screen and in print.
    `states` are scripts that switch the page; each is tried too."""
    from playwright.sync_api import sync_playwright
    look = """() => [...document.querySelectorAll('.fig [data-of]')].map(pair => { const [a, b] = [...pair.children].map(top => [top, ...top.querySelectorAll('*')]
        .map(e => { const s = getComputedStyle(e); return Object.fromEntries([...s].map(k => [k, s.getPropertyValue(k)])); }));
        return a.flatMap((s, i) => Object.keys(s).filter(k => s[k] !== b[i][k]).map(k => pair.dataset.of + ': ' + k + ' is ' + s[k] + ', not ' + b[i][k])); })"""
    tried, out = 0, []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for media, width, height in (("screen", 390, 844), ("screen", 1280, 900), ("print", 760, 1000)):
            for state in ("", *states):
                page = browser.new_page(viewport={"width": width, "height": height})
                page.emulate_media(media=media)
                page.goto(Path(page_path).as_uri())
                page.evaluate(f"() => {{ {state} }}")
                found = page.evaluate(look)
                tried = len(found)
                out += sorted({f"{media} {width} {state}: {f}" for one in found for f in one})
                own = page.evaluate("() => { const e = s => getComputedStyle(document.querySelector('.fig ' + s)); return [e('[data-of=bar] rect').stroke, e('[data-of=bar] svg').width]; }")
                out += [] if own == ["rgb(1, 2, 3)", "20px"] else [f"{media} {width} {state}: the figure's own stroke and width are {own}"]
                page.close()
        browser.close()
    return tried, out
