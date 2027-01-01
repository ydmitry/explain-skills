import importlib.util
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from util import LIVE, SKILLS, STILL, run

R = "render-page/scripts/render.py"
C = "render-page/scripts/page_check.py"
F = "draw-figures/scripts/figures.py"
CLAIM = "Before the fix 3 of 8 checks passed, after it all 8 pass."
FIG = f'''<svg xmlns="http://www.w3.org/2000/svg" id="fig-1" viewBox="0 0 320 120" role="img"
     aria-label="{CLAIM}">
  <defs><style>
    #fig-1 .lbl {{ font-size: 12px; }}
  </style></defs>
  <rect x="24" y="40" width="42" height="20" rx="4" style="fill:var(--error)"/>
  <text class="lbl" x="24" y="84">3 of 8 pass</text>
  <rect x="184" y="40" width="112" height="20" rx="4" style="fill:var(--ok)"/>
  <text class="lbl" x="184" y="84">all 8 pass</text>
</svg>
'''
BRIEF = f"## fig-1\nclaim: {CLAIM}\nshape: the Gap\ndata: 3 of 8, then 8 of 8\nconstraints: none\n"
TEXT = f"""# The fix and the checks

**The fix made every check pass.** Before it most of them failed. See `run.log`.

## What changed

The guard now runs first, so a bad header never registers. It is [documented](https://example.com/guard).

Figure: {CLAIM}

1. Parse the header.
2. Run the guard.
   - It reads the name.
   - It reads the description.

| Check | Before | After |
|---|---|---|
| name | fail | pass |
| description | fail | pass |

```
guard --strict a < b
```

> A header that fails is never registered.

## Limits

One run, one machine.
"""
HAS_BROWSER = importlib.util.find_spec("playwright") is not None


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.text = self.root / "text.md"
        self.page = self.root / "text.html"
        self.figs = self.root / "figures" / "text"
        self.figs.mkdir(parents=True)
        self.text.write_text(TEXT)
        (self.figs / "fig-1.svg").write_text(FIG)
        (self.figs / "brief.md").write_text(BRIEF)

    def tearDown(self):
        self.tmp.cleanup()

    def render(self, text=None, *more):
        if text is not None:
            self.text.write_text(text)
        code, out = run(R, self.text, *more)
        return code, out, self.page.read_text() if self.page.exists() else ""

    def last(self, out):
        return out.strip().split("\n")[-1]


class Render(Folder):
    def test_the_page_holds_the_title_the_sections_and_the_text(self):
        code, out, html = self.render()
        self.assertEqual(code, 0, out)
        self.assertIn("<title>The fix and the checks</title>", html)
        self.assertIn("<h1>The fix and the checks</h1>", html)
        self.assertRegex(html, r'<h2 id="what-changed">What changed</h2>')
        self.assertRegex(html, r'<a href="#what-changed">What changed</a>')
        self.assertRegex(html, r'<a href="#limits">Limits</a>')
        self.assertIn("<strong>The fix made every check pass.</strong>", html)
        self.assertIn("<code>run.log</code>", html)
        self.assertIn('<a href="https://example.com/guard">documented</a>', html)

    def test_marks_inside_code_do_not_close_the_text_around_it(self):
        code, out, html = self.render("# T\n\n**It covers only `src/**/*.ts`.** Then *all `*.md` files* and ~~the `~~old` ones~~, **5 ` more**.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("<strong>It covers only <code>src/**/*.ts</code>.</strong>", html)
        self.assertIn("<em>all <code>*.md</code> files</em>", html)
        self.assertIn("<del>the <code>~~old</code> ones</del>", html)
        self.assertIn("<strong>5 ` more</strong>", html)              # a backtick with no partner opens no code
        (self.root / "dot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        code, out, html = self.render("# T\n\n![**Only `src/**`**, not `**`](dot.png)\n")
        self.assertIn('<img alt="Only src/**, not **"', html)

    def test_lists_nest_and_a_table_and_code_and_a_quote_are_rendered(self):
        code, out, html = self.render()
        flat = re.sub(r"\s+", " ", html)
        self.assertRegex(flat, r"<ol> ?<li>Parse the header\.</li> ?<li>Run the guard\. ?<ul> ?<li>It reads the name\.</li>")
        self.assertRegex(flat, r"<th>Check</th> ?<th>Before</th>")
        self.assertRegex(flat, r"<td>description</td> ?<td>fail</td> ?<td>pass</td>")
        self.assertIn("guard --strict a &lt; b", html)
        self.assertRegex(flat, r"<blockquote> ?<p>A header that fails is never registered\.</p> ?</blockquote>")

    def test_bullets_after_a_numbered_list_are_a_list_of_their_own(self):
        for gap in ("\n", ""):
            code, out, html = self.render(f"# T\n\n1. Parse.\n2. Run.\n{gap}- a log\n- a page\n{gap}3. Stop.\n")
            self.assertEqual(code, 0, out)
            self.assertIn("<ol>\n<li>Parse.</li>\n<li>Run.</li>\n</ol>\n<ul>\n<li>a log</li>\n<li>a page</li>\n</ul>\n"
                          '<ol start="3">\n<li>Stop.</li>\n</ol>', html)
            code, out = run(C, self.page, self.text, "--no-measure")
            self.assertEqual(code, 0, out)
        code, out, html = self.render("# T\n\n```python\nretries = 3\n```\n\n1. `retries = 3` caps the attempts.\n\n- An ordinary bullet.\n")
        self.assertEqual(code, 0, out)                          # no hint of the code above it
        self.assertIn("<ul>\n<li>An ordinary bullet.</li>\n</ul>", html)

    def test_the_figure_stands_inline_with_the_marks_sentence_above_it(self):
        code, out, html = self.render()
        self.assertIn('id="fig-1"', html)
        self.assertRegex(re.sub(r"\s+", " ", html), rf"<figure> ?<figcaption>{re.escape(CLAIM)}</figcaption> ?<div class=\"fig\">")
        self.assertNotIn("Figure:", html)
        self.assertRegex(html, r"max-width:\s*320px")
        self.assertRegex(html, r"min-width:\s*256px")

    def test_a_style_on_the_root_is_kept_but_not_its_size_or_place(self):
        for style in ("style='font:11px \"Fira Code\", monospace; WIDTH: 900px; --ink:#123; position:absolute;max-width:50px'",
                      'style="font:11px &quot;Fira Code&quot;, monospace;--ink:#123;height:20px;display:inline"'):
            (self.figs / "fig-1.svg").write_text(FIG.replace("<svg ", f"<svg {style} ", 1))
            root = re.search(r'<svg [^>]*id="fig-1"[^>]*>', self.render()[2]).group(0)
            self.assertEqual(re.findall(r'\sstyle="([^"]*)"', root), ["font:11px &quot;Fira Code&quot;, monospace;--ink:#123;max-width:320px;min-width:256px"], root)

    def test_a_placed_figure_loses_its_token_block_and_its_image_line(self):
        run(F, "place", self.text)
        self.assertIn("data-tokens", (self.figs / "fig-1.svg").read_text())
        code, out, html = self.render()
        self.assertEqual(code, 0, out)
        self.assertNotIn("data-tokens", html)
        self.assertNotIn("<img", html)
        self.assertEqual(html.count('id="fig-1"'), 1)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_a_class_name_of_the_page_does_nothing_to_a_figures_shapes(self):
        from util import touched, twins
        (self.figs / "fig-1.svg").write_text(twins(re.search(r"<style>(.*?)</style>", self.render()[2], re.S).group(1)))
        self.render()
        tried, found = touched(self.page, "document.body.classList.add('skim')")
        self.assertGreater(tried, 40)
        self.assertEqual("\n".join(found[:12]), "")

    def test_the_rest_of_a_paragraph_after_its_first_sentence_is_marked(self):
        code, out, html = self.render()
        self.assertIn('The guard now runs first, so a bad header never registers.<span class="rest"> It is <a', html)

    def test_bold_and_italic_nest_either_way(self):
        for text, shown in (("*Note: **do not** run*", "<em>Note: <strong>do not</strong> run</em>"),
                            ("_Note: __do not__ run_", "<em>Note: <strong>do not</strong> run</em>"),
                            ("***both***", "<em><strong>both</strong></em>"),
                            ("***Do not** run*", "<em><strong>Do not</strong> run</em>"),
                            ("**Run it *twice***", "<strong>Run it <em>twice</em></strong>"),
                            ("***Never* run it**", "<strong><em>Never</em> run it</strong>"),
                            ("*Run `a**b`, **not** `*`*", "<em>Run <code>a**b</code>, <strong>not</strong> <code>*</code></em>"),
                            ("**one** *two* **three**", "<strong>one</strong> <em>two</em> <strong>three</strong>"),
                            ("2 * 3 ** 4 * 5", "2 * 3 ** 4 * 5")):
            code, out, html = self.render(f"# T\n\nSee: {text}\n")
            self.assertIn(f"<p>See: {shown}</p>", html)

    def test_the_page_asks_the_network_for_nothing(self):
        code, out, html = self.render()
        self.assertNotRegex(html, r'<(?:script|link|img|iframe)[^>]+(?:src|href)="https?:')
        self.assertNotIn("@import", html)
        self.assertNotRegex(html, r"url\(\s*[\"']?https?:")

    def test_a_picture_and_a_figure_whose_path_holds_brackets(self):
        """`place` writes such a path between < and >, as Markdown asks."""
        (self.root / "dot (1).png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (self.root / "figures" / "text").rename(self.root / "figures" / "text (2)")
        self.text = self.text.rename(self.root / "text (2).md")
        self.page = self.root / "text (2).html"
        self.text.write_text(TEXT + "\n![a dot](<dot (1).png>)\n")
        self.assertEqual(run(F, "place", self.text)[0], 0)
        self.assertIn("(<figures/text (2)/fig-1.svg>)", self.text.read_text())
        code, out, html = self.render()
        self.assertEqual(code, 0, out)
        self.assertEqual(re.findall('<img alt="([^"]*)"', html), ["a dot"])
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)

    def test_what_it_prints(self):
        code, out, html = self.render()
        self.assertIn(str(self.page), out)
        self.assertEqual(self.last(out), "Page written: 2 sections, 1 figure.")

    def test_a_page_it_did_not_write_is_left_alone(self):
        self.page.write_text("<h1>Made by hand</h1>\n")
        code, out, html = self.render()
        self.assertEqual(code, 1, out)
        self.assertIn(f"ERROR {self.page} is there already", out)
        self.assertEqual(self.last(out), "FIX: 1 problem. No page was written.")
        self.assertEqual(html, "<h1>Made by hand</h1>\n")

    def test_a_page_it_wrote_or_an_empty_file_is_written_over(self):
        self.page.write_text("")
        self.render()
        code, out, html = self.render(TEXT.replace("One run", "Two runs"))
        self.assertEqual(code, 0, out)
        self.assertIn("Two runs, one machine.", html)

    def test_a_mermaid_block_is_refused(self):
        code, out, html = self.render("# T\n\n```mermaid\ngraph LR; a-->b\n```\n")
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 3", out)
        self.assertIn("mermaid", out)
        self.assertEqual(html, "")

    def test_raw_html_is_refused(self):
        code, out, html = self.render("# T\n\n<div>raw</div>\n\nA line with <br> in it.\n")
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 3", out)
        self.assertIn("ERROR line 5", out)
        self.assertEqual(self.last(out), "FIX: 2 problems. No page was written.")

    def test_an_angle_bracket_that_is_no_tag_is_shown(self):
        code, out, html = self.render("# T\n\nUse it when a < b and b > c.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("a &lt; b and b &gt; c", html)

    def test_a_character_written_by_its_name_is_shown_as_that_character(self):
        code, out, html = self.render("# Q&amp;A\n\n## 5&nbsp;km\n\nA &lt;b&gt; tag, &copy; &#169; &#xA9; caf&eacute; C&num;, <https://example.com/?a=1&amp;b=2>.\n\n"
                                      "Kept: `&lt;`, \\&lt;, R&D, &copy 2026, &nosuch;.\n\n```\n&lt;\n```\n")
        self.assertEqual(code, 0, out)
        self.assertIn("<title>Q&amp;A</title>", html)
        self.assertIn('<h2 id="5-km">5\u00a0km</h2>', html)
        self.assertIn("<p>A &lt;b&gt; tag, \u00a9 \u00a9 \u00a9 caf\u00e9 C#, "
                      '<a class="url" href="https://example.com/?a=1&amp;b=2">https://example.com/?a=1&amp;b=2</a>.</p>', html)
        self.assertIn("<p>Kept: <code>&amp;lt;</code>, &amp;lt;, R&amp;D, &amp;copy 2026, &amp;nosuch;.</p>", html)
        self.assertRegex(html, r"<pre>.*&amp;lt;.*</pre>")
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)

    def test_the_check_reads_such_a_character_as_the_page_does(self):
        for text in ("Code `a &lt;\nb &gt;` runs on, &lt; not.", "1&#46; is no list", "&#91;a&#93;(b) is no link", "> `a &lt;\n> b`", "| ` | &lt; |\n|---|---|\n| ` | b |"):
            self.assertEqual(self.render(f"# T\n\n{text}\n")[0], 0)
            code, out = run(C, self.page, self.text, "--no-measure")
            self.assertEqual(code, 0, (text, out))

    def test_a_picture_from_the_web_is_refused_and_a_local_one_is_carried_in_the_page(self):
        code, out, html = self.render("# T\n\n![a chart](https://example.com/c.png)\n")
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 3", out)
        (self.root / "dot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        code, out, html = self.render("# T\n\n![a dot](dot.png)\n")
        self.assertEqual(code, 0, out)
        self.assertIn('<img alt="a dot" src="data:image/png;base64,', html)

    def test_a_mark_with_no_figure_is_refused(self):
        (self.figs / "fig-1.svg").unlink()
        code, out, html = self.render()
        self.assertEqual(code, 1)
        self.assertIn("fig-1", out)

    def test_every_picture_of_a_line_is_shown(self):
        for name in ("before", "after"):
            (self.root / f"{name}.png").write_bytes(name.encode())
        for gap in (" ", "", "  "):
            code, out, html = self.render(f"# T\n\n![Before](before.png){gap}![After](after.png)\n")
            self.assertEqual(code, 0, out)
            self.assertIn('<p><img alt="Before" src="data:image/png;base64,YmVmb3Jl"> <img alt="After" src="data:image/png;base64,YWZ0ZXI="></p>', html)
            code, out = run(C, self.page, self.text, "--no-measure")
            self.assertEqual(code, 0, out)
        code, out, html = self.render("# T\n\n![Before](before.png) and ![After](after.png)\n")
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 3: a picture inside a line of text", out)

    def test_a_text_with_no_title_needs_one(self):
        code, out, html = self.render("Just a paragraph.\n")
        self.assertEqual(code, 1)
        self.assertIn("title", out)
        code, out, html = self.render("Just a paragraph.\n", "--title", "A note")
        self.assertEqual(code, 0, out)
        self.assertIn("<h1>A note</h1>", html)

    def test_two_spaces_or_a_backslash_at_a_line_end_break_the_line(self):
        code, out, html = self.render("# T\n\n**Owner:** Ann  \n**State:** done\\\nand **closed  \ntoday**, one\nline.  \n\n- a  \n  b\n\n> c\\\n> d\\\n")
        self.assertEqual(code, 0, out)
        self.assertIn("<p><strong>Owner:</strong> Ann<br>\n<strong>State:</strong> done<br>\nand <strong>closed<br>\ntoday</strong>, one line.</p>", html)
        self.assertIn("<li><p>a<br>\nb</p></li>", html)
        self.assertIn("<p>c<br>\nd\\</p>", html)                     # at the end of a paragraph there is nothing to break
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)

    def test_settings_at_the_top_and_a_line_wrapped_paragraph(self):
        code, out, html = self.render("---\nname: x\n---\n\n# T\n\nOne line\nand its second half.\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("name: x", html)
        self.assertIn("<p>One line and its second half.</p>", html)

    def test_a_table_right_under_a_line_of_text_is_a_table(self):
        rows = "| Run | Passed |\n|---|---|\n| 1 | all |\n"
        code, out, html = self.render(f"# T\n\n**Results:**\n{rows}\n- In a list:\n  {rows.replace(chr(10), chr(10) + '  ')}\n")
        self.assertEqual(code, 0, out)
        self.assertIn('<p><strong>Results:</strong></p>\n<div class="scroll"><table>\n<thead><tr>\n<th>Run</th>\n<th>Passed</th>', html)
        self.assertIn('<p>In a list:</p>\n<div class="scroll"><table>', html)
        self.assertEqual(html.count("<td>all</td>"), 2)
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)

    def test_a_sentence_that_holds_a_pipe_stays_a_sentence(self):
        code, out, html = self.render("# T\n\nIt reads\na | b as a choice\nof two.\n\nOne row,\n| a | b |\n|---|\n")
        self.assertNotIn("<table>", html)
        self.assertIn("<p>It reads a | b as a choice of two.</p>", html)
        code, out, html = self.render("# T\n\nIt reads\na | b\n---\n")
        self.assertIn("ERROR line 5: a line of = or - right under text", out)

    def test_two_headings_with_the_same_words_get_two_ids(self):
        code, out, html = self.render("# T\n\n## Limits\n\na\n\n## Limits\n\nb\n")
        self.assertIn('id="limits"', html)
        self.assertIn('id="limits-2"', html)

    def test_a_heading_that_ends_in_a_hash_keeps_it(self):
        code, out, html = self.render("# Learning C#\n\nWe ported it.\n\n## Why F# and C#\n\nBecause.\n\n## Limits ##\n\nOne.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("<title>Learning C#</title>", html)
        self.assertIn("<h1>Learning C#</h1>", html)
        self.assertIn('<h2 id="why-f-and-c">Why F# and C#</h2>', html)
        self.assertIn('<a href="#why-f-and-c">Why F# and C#</a>', html)
        self.assertIn('<h2 id="limits">Limits</h2>', html)

    def test_a_figure_that_would_run_or_fetch_is_refused(self):
        """`check` may never have run, so the renderer looks for itself."""
        for root, inside, name in LIVE:
            (self.figs / "fig-1.svg").write_text(FIG.replace(' role="img"', ' role="img"' + root).replace("</svg>", inside + "</svg>"))
            code, out, html = self.render()
            self.assertEqual((code, html), (1, ""), (root, inside, out))
            self.assertRegex(out, r"ERROR line 9: fig-1\.svg ")
            self.assertIn(name, out)
        (self.figs / "fig-1.svg").write_text('<!DOCTYPE svg SYSTEM "><script>alert(1)</script>">\n' + FIG)
        self.assertIn("fig-1.svg holds a <!DOCTYPE>", self.render()[1])
        for inside in ('<title><style><!--</style><img src="x" onerror="alert(1)"/>--></style></title>', '<desc><image src="https://a.example/x.png"/></desc>'):
            (self.figs / "fig-1.svg").write_text(FIG.replace("</svg>", inside + "</svg>"))
            self.assertIn("> inside a <", self.render()[1])
        (self.figs / "fig-1.svg").write_text(FIG.replace(' role="img"', """ role="img" a=" style='" b=' c=" onload=alert(1) '"""))
        self.assertEqual(self.render()[2], "")

    def test_a_figure_that_stands_still_is_shown(self):
        for inside in STILL:
            (self.figs / "fig-1.svg").write_text(FIG.replace("</svg>", inside + "</svg>"))
            code, out, html = self.render()
            self.assertEqual(code, 0, (inside, out))
            self.assertIn(inside, html)

    def test_a_link_that_runs_a_script_is_refused(self):
        for url in ("javascript:alert`1`", "JaVaScript:alert`1`", "\x01javascript:alert`1`", "&#106;avascript:x", "java&Tab;script&colon;x", "vbscript:x", "data:text/html,x"):
            code, out, html = self.render(f"# T\n\nSee [the note]({url}) here.\n")
            self.assertEqual((code, html), (1, ""), url)
            self.assertIn("ERROR line 3: a link", out)
        for url in ("retry.py:12", "vscode://file/a.py", "tel:112", "#javascript:", "notes.md", "https://a.example/?q=javascript:x", "mailto:a@a.example"):
            code, out, html = self.render(f"# T\n\nSee [the note]({url}) here.\n")
            self.assertEqual(code, 0, (url, out))
            self.assertIn(f'<a href="{url}">', html)
            self.page.unlink()

    def test_a_link_with_parentheses_in_its_address_is_whole(self):
        code, out, html = self.render("# T\n\nSee [the article](https://en.wikipedia.org/wiki/Retry_(computing)) for more.\n")
        self.assertEqual(code, 0, out)
        self.assertIn('See <a href="https://en.wikipedia.org/wiki/Retry_(computing)">the article</a> for more.', html)


LINK_ROW = ("- Measuring: [feedback](https://docs.example/feedback), [evals](https://docs.example/evals), "
            "[custom scorers](https://docs.example/scorers), [datasets](https://docs.example/datasets)\n")


class ManyLinks(Folder):
    """A line that is mostly links is shown as a row of chips that a thumb can hit; links in a sentence stay in it."""

    def test_a_line_made_of_links_is_a_row_of_chips_with_its_commas_hidden(self):
        code, out, html = self.render(f"# T\n\n{LINK_ROW}")
        self.assertEqual(code, 0, out)
        self.assertIn('<span class="links">Measuring: <a href="https://docs.example/feedback">feedback</a>'
                      '<span class="sep">,</span> <a href="https://docs.example/evals">evals</a>', html)

    def test_a_paragraph_made_of_links_is_a_row_of_chips_too(self):
        code, out, html = self.render("# T\n\nRead: [one](a.md), [two](b.md) and [three](c.md).\n")
        self.assertIn('<p class="links">Read: <a href="a.md">one</a><span class="sep">,</span> <a href="b.md">two</a> and', html)

    def test_links_in_a_sentence_stay_in_the_sentence(self):
        text = ("# T\n\nThe guard runs first, as [the guide](https://g.example) says, so a bad header never registers; "
                "[the test](t.py) and [the log](run.log) show it on every run of the suite we made last week.\n")
        code, out, html = self.render(text)
        self.assertNotIn('class="links"', html)
        self.assertNotIn('class="sep"', html)

    def test_two_links_are_no_row(self):
        code, out, html = self.render("# T\n\n- Docs: [one](a.md), [two](b.md)\n")
        self.assertNotIn('class="links"', html)

    def test_a_bare_address_is_marked_to_keep_to_one_line(self):
        code, out, html = self.render("# T\n\nThe page is <https://docs.example/a/very/long/path/to/the/page>.\n")
        self.assertIn('<a class="url" href="https://docs.example/a/very/long/path/to/the/page">', html)

    def test_a_paragraph_may_open_with_an_address_in_angle_brackets(self):
        code, out, html = self.render("# T\n\n<https://example.com/guide> says how.\n\n- <https://example.com/b>\n\n<mailto:me@example.com>\n")
        self.assertEqual(code, 0, out)
        self.assertIn('<p><a class="url" href="https://example.com/guide">https://example.com/guide</a> says how.</p>', html)
        self.assertIn('<li><a class="url" href="https://example.com/b">https://example.com/b</a></li>', html)
        self.assertIn('<p><a class="url" href="mailto:me@example.com">me@example.com</a></p>', html)
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)
        code, out, html = self.render("# T\n\n<https://example.com/guide> and <b>raw</b>.\n")
        self.assertIn("ERROR line 3: raw HTML (<b>)", out)

    def test_links_take_the_colour_of_the_text_and_the_accent_on_hover(self):
        code, out, html = self.render(f"# T\n\n{LINK_ROW}")
        style = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
        self.assertRegex(style, r"main a \{[^}]*color: inherit")
        self.assertRegex(style, r"main a:hover[^{]*\{[^}]*color: var\(--accent\)")

    def test_a_page_with_a_row_of_chips_passes_the_check(self):
        self.render(f"# T\n\nThe sources.\n\n{LINK_ROW}\nAnd <https://docs.example/a/long/one>.\n")
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)


class SystemPython(unittest.TestCase):
    PYTHON = Path("/usr/bin/python3")

    def test_both_scripts_parse_on_the_system_python_below_3_12(self):
        if not self.PYTHON.is_file():
            self.skipTest(f"{self.PYTHON} is not there")
        old = subprocess.run([str(self.PYTHON), "-c", "import sys; print(sys.version_info < (3, 12))"],
                             capture_output=True, text=True).stdout.strip()
        if old != "True":
            self.skipTest(f"{self.PYTHON} is 3.12 or newer")
        for script in (R, C):
            done = subprocess.run([str(self.PYTHON), "-c", "import sys; compile(open(sys.argv[1], encoding='utf-8').read(), sys.argv[1], 'exec')",
                                   str(SKILLS / script)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, f"{script}: {done.stderr}")


class Contract(unittest.TestCase):
    def test_the_two_scripts_call_the_same_drawings_unsafe(self):
        """Each skill works without the other, so each holds the list and its reader."""
        cut = lambda script: re.search(r"^DRAWS = .*?^    return out \+ .*?$", (SKILLS / script).read_text(), re.S | re.M).group(0)
        self.assertEqual(cut(F), cut(R))

    def test_the_two_skills_hold_the_same_tokens(self):
        self.assertEqual((SKILLS / "draw-figures/assets/tokens.css").read_text(),
                         (SKILLS / "render-page/assets/tokens.css").read_text())


class PageCheck(Folder):
    def check(self, *more):
        return run(C, self.page, self.text, "--no-measure", *more)

    def test_a_page_just_rendered_passes(self):
        self.render()
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertRegex(self.last(out), r"^OK: nothing to fix\. Checked: \d+ words, sizes not measured\.$")
        self.assertNotRegex(out, r"\b[a-z_]+=\w")

    def test_a_page_edited_by_hand_is_a_problem(self):
        self.render()
        self.page.write_text(self.page.read_text().replace("One run, one machine.", "One run, one machine, and it was great."))
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM not-the-render", out)
        self.assertIn("PROBLEM words-differ", out)

    def test_a_text_that_shows_an_import_or_an_address_asks_for_nothing(self):
        claim = "The rule `@import url(https://example.com/a.css)` goes."
        (self.figs / "fig-1.svg").write_text(FIG.replace(CLAIM, claim.replace("`", "")).replace("all 8 pass", "@import is gone"))
        self.render(f'# No more @import\n\nStart with `@import "tailwindcss";`, not with `url(https://example.com/a.woff2)`.\n\n'
                    f"Figure: {claim}\n\n```css\n@import url('//example.com/b.css');\n```\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_a_page_that_asks_the_web_for_a_file_is_a_problem(self):
        page = self.render()[2]
        for asks in ("<style>@import '//example.com/a.css';</style>", "<style>p { background: url( 'https://example.com/a.png'); }</style>",
                     "<p style='background:url(\"https://example.com/a.png\")'></p>", '<svg><rect fill="url(//example.com/a.svg#p)"/></svg>',
                     '<svg><image href="https://example.com/a.png"/></svg>', '<img src="//example.com/a.png">'):
            self.page.write_text(page.replace("<main>", "<main>" + asks))
            code, out = self.check()
            self.assertEqual(out.count("PROBLEM network"), 1, f"{asks}\n{out}")

    def test_a_text_changed_after_the_render_is_a_problem(self):
        self.render()
        self.text.write_text(TEXT.replace("One run", "Two runs"))
        code, out = self.check()
        self.assertIn("PROBLEM not-the-render", out)

    def test_a_figure_with_shapes_closed_by_an_end_tag_passes(self):
        for shape in ("rect", "circle", "path", "image"):
            closed = FIG.replace("</svg>", f'  <g><{shape} x="24" y="96" width="42" height="9"><title>new</title></{shape}></g>\n  <text x="24" y="112">after</text>\n</svg>')
            (self.figs / "fig-1.svg").write_text(closed)
            self.render()
            code, out = self.check()
            self.assertEqual(code, 0, f"{shape}: {out}")

    def test_words_in_the_bar_are_not_counted_as_text(self):
        self.render()
        code, out = self.check()
        self.assertNotIn("Skim", out)

    def test_a_hash_lost_from_a_word_is_a_problem(self):
        self.render("# T\n\nWe use C# daily.\n")
        self.page.write_text(self.page.read_text().replace("We use C# daily.", "We use C daily."))
        code, out = self.check()
        self.assertIn("PROBLEM words-differ", out)

    def test_a_hash_escaped_in_the_text_passes(self):
        self.render("# Learning C\\#\n\nWe use C\\# daily, and `C\\#` in code.\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_a_stray_parenthesis_on_the_page_is_a_problem(self):
        self.render()
        self.page.write_text(self.page.read_text().replace("documented</a>.", "documented</a>)."))
        code, out = self.check()
        self.assertIn("PROBLEM words-differ", out)

    def test_a_link_shown_as_code_and_one_over_a_line_end_pass(self):
        for text in ("Write `[the docs](https://example.com/a)`, then [open it](https://example.com/b).",
                     "Read [the docs of\nthe guard](https://example.com/a) first.",
                     "> Read [the docs of\n> the guard](https://example.com/a) first.",
                     "- One ` is a mark.\n- Read [the docs of\n  the `guard`](https://example.com/a) first, not `[it\n  self](https://example.com/b)`.",
                     "Write `<mailto:a@example.com>`, not <mailto:b@example.com>.",
                     "It prints \\[the docs\\](https://example.com/a) and [](https://example.com/b) as they are."):
            self.render(f"# T\n\n{text}\n")
            code, out = self.check()
            self.assertEqual(code, 0, f"{text}\n{out}")

    def test_an_address_the_page_should_not_print_is_a_problem(self):
        self.render("# T\n\nRead [the docs of\nthe guard](https://example.com/a), not `[x](https://example.com/b)`.\n")
        for old, new in (("the guard</a>", "the guard</a>(https://example.com/a)"), ("[x](https://example.com/b)", "x")):
            page = self.page.read_text()
            self.assertIn(old, page)
            self.page.write_text(page.replace(old, new))
            self.assertIn("PROBLEM words-differ", self.check()[1])
            self.page.write_text(page)

    def test_a_link_with_parentheses_in_its_address_passes(self):
        self.render("# T\n\nSee [the docs (v2)](https://example.com/a_(b)) and (this) too.\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_a_rendered_page_fits_a_phone(self):
        self.render()
        code, out = run(C, self.page, self.text)
        self.assertIn(" words, sizes measured.", out)
        self.assertEqual(code, 0, out)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_a_page_wider_than_a_phone_is_a_problem(self):
        self.render()
        self.page.write_text(self.page.read_text().replace("<main>", '<main><div style="width:900px">x</div>'))
        code, out = run(C, self.page, self.text)
        self.assertIn("PROBLEM overflow", out)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
class RelativePaths(Folder):
    def test_the_page_check_measures_when_the_paths_are_relative(self):
        self.render()
        code, out = run(C, "text.html", "text.md", cwd=self.root)
        self.assertIn(" words, sizes measured.", out)
        self.assertEqual(code, 0, out)


@unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
class PhoneWidth(Folder):
    def test_a_figure_cut_off_on_a_phone_is_a_note(self):
        (self.figs / "fig-1.svg").write_text(FIG.replace('viewBox="0 0 320 120"', 'viewBox="0 0 560 120"'))
        self.render()
        code, out = run(C, self.page, self.text)
        self.assertIn("NOTE figure-cut-off fig-1", out)
        self.assertTrue(self.last(out).startswith("OK: nothing to fix. Checked:"), out)
        self.assertEqual(code, 0, out)

    def test_a_figure_that_shows_whole_on_a_phone_is_no_warning(self):
        self.render()
        code, out = run(C, self.page, self.text)
        self.assertNotIn("figure-cut-off", out)
        self.assertNotIn("warning", self.last(out))
