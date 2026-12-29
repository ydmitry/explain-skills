"""Run a skill's script the way a session does: as a command, in a folder of its own."""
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
