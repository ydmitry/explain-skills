import re
import sys
import unittest

from test_render import C, HAS_BROWSER, Folder
from util import SKILLS, run

sys.path.insert(0, str(SKILLS / "render-page/scripts"))
import codeblock as B  # noqa: E402

CODE = """def stop(child):
    ask(child)
    if wait(child, 5):
        return True
    kill(child)
    return True"""
HINTED = f"""# Stopping

**A child is asked, then killed.**

[`src/stop.py:12-17`](https://example.com/stop.py#L12-L17)

```python
{CODE}
```

1. `ask(child)` is the polite way.
2. `kill(child)` ends what is left. It gives **no** warning.
"""


def flat(html):
    return re.sub(r"\s+", " ", html)


class Label(unittest.TestCase):
    def test_a_path_with_lines_is_a_label_however_it_is_written(self):
        for line in ("`src/a.py:12-20`", "[`src/a.py:12-20`](https://x.y/a.py#L12-L20)", "From `src/a.py`, lines 12 to 20:", "**After**, `src/a.py:12-20`:"):
            self.assertEqual(B.label_of(line)["lines"], [(12, 20)], line)
        self.assertEqual(B.label_of("`a.py:12-14, 30-35`")["lines"], [(12, 14), (30, 35)])

    def test_a_word_with_a_colon_is_a_label_and_a_sentence_is_not(self):
        self.assertEqual(B.label_of("Before:")["words"], ["Before"])
        for line in ("The run writes its result to `out.json` when it ends.", "Here is the guard.", "Run it like this and wait for the end:", "## Head:"):
            self.assertIsNone(B.label_of(line), line)


    def test_a_few_more_words_are_a_label_when_a_path_and_a_colon_say_so(self):
        self.assertEqual(B.label_of("`docker-compose.yml`, the end of `openclaw-cli`:")["ext"], "yml")
        self.assertIsNone(B.label_of("It then looks at the clock in `src/a.py`:"))

    def test_a_label_that_judges_its_code_says_so(self):
        for line, said in (("Avoid:", " no"), ("**Prefer:**", " yes"), ("Before:", ""), ("`do.py:3`", "")):
            self.assertEqual(B.verdict(B.label_of(line)), said, line)

    def test_do_not_judges_as_dont_does_and_do_still_praises(self):
        for line, said in (("Do not:", " no"), ("**Do NOT write:**", " no"), ("Don't:", " no"), ("Don’t:", " no"), ("Do:", " yes"), ("Do this:", " yes"),
                           ("Not nested:", "")):
            self.assertEqual(B.verdict(B.label_of(line)), said, line)


class Changed(unittest.TestCase):
    def words(self, *body):
        return {k: [body[k][a:b] for a, b in v] for k, v in B.changed(list(body)).items()}

    def test_the_words_that_differ_are_found(self):
        self.assertEqual(self.words("-if status == 200:", "+if status != 503:"), {0: ["==", "200"], 1: ["!=", "503"]})
        self.assertEqual(self.words(" x", "-f(a)", "-g(a)", "+f(a, b)", "+g(a)"), {3: [", b"]})

    def test_lines_that_did_not_replace_one_another_are_left_alone(self):
        self.assertEqual(self.words("-import os", "+return total * 2"), {})
        self.assertEqual(self.words("-a = 1", "+a = 2", "+b = 3"), {})
        self.assertEqual(self.words("--- a/x.py", "+++ b/x.py", "@@ -1 +1 @@", "+x"), {})


class Numbers(unittest.TestCase):
    def nums(self, body, label, kind="code"):
        return B.numbers(body.split("\n"), B.label_of(label), kind)

    def test_lines_are_numbered_from_the_label(self):
        self.assertEqual(self.nums("a\nb\nc", "`a.py:7-9`"), ([7, 8, 9], ""))
        self.assertEqual(self.nums("a\nb\nc", "`a.py:7`")[0], [7, 8, 9])
        self.assertEqual(self.nums("a\nb", "`a.py`"), ([None, None], ""))

    def test_a_gap_keeps_the_numbers_true(self):
        self.assertEqual(self.nums("a\n# ...\nb\nc", "`a.py:7, 20-21`")[0], [7, None, 20, 21])
        self.assertEqual(self.nums("a\nb\n...\nc", "`a.py:7-30`")[0], [7, 8, None, 30])

    def test_a_label_that_does_not_fit_gives_no_numbers_and_says_why(self):
        nums, why = self.nums("a\nb", "`a.py:7-9`")
        self.assertEqual(nums, [None, None])
        self.assertIn("lines 7-9", why)

    def test_a_diff_is_numbered_by_its_own_header(self):
        self.assertEqual(self.nums("@@ -4,2 +9,2 @@\n a\n-b\n+c\n d", "`a.py`", "diff")[0], [None, 9, 5, 10, 11])


class Tie(unittest.TestCase):
    BODY = CODE.split("\n")

    def test_a_hint_lands_on_the_line_that_holds_its_code(self):
        ties, wrong = B.tie(["`ask(child)` asks", "**`kill(child)`** kills"], self.BODY)
        self.assertEqual([t[0] for t in ties], [1, 4])
        self.assertIsNone(wrong)

    def test_an_ordinary_list_is_left_alone(self):
        self.assertEqual(B.tie(["First do this", "`other()` is not here"], self.BODY), (None, None))

    def test_a_piece_on_two_lines_is_refused_unless_it_is_one_whole_line(self):
        self.assertIn("stands on 4 lines", B.tie(["`child` is it"], self.BODY)[1])
        ties, _ = B.tie(["`exit 1` ends it"], ["# exit 1 is bad", "exit 1"])
        self.assertEqual(ties[0][0], 1)

    def test_whole_lines_that_repeat_are_taken_in_order(self):
        ties, _ = B.tie(["`return True` when it stopped", "`return True` after the kill"], self.BODY)
        self.assertEqual([t[0] for t in ties], [3, 5])

    def test_the_same_change_made_twice_in_a_diff_is_hinted_at_the_first(self):
        body = ["-ask(A)", "+ask(A, B)", " wait()", "-kill(A)", "+kill(A, B)"]
        self.assertEqual(B.tie(["`A, B` catches both"], body, True)[0], [(1, 5, 9)])
        self.assertIn("stands on 2 lines", B.tie(["`A, B` catches both"], body)[1])

    def test_a_piece_that_is_not_there_beside_others_is_refused(self):
        self.assertIn("no line of the code holds", B.tie(["`ask(child)` asks", "`kill(kid)` kills"], self.BODY)[1])
        self.assertIn("does not open with a piece", B.tie(["`ask(child)` asks", "Then it is killed"], self.BODY)[1])


class Cards(Folder):
    def test_the_hint_stands_under_its_line_with_the_piece_marked(self):
        code, out, html = self.render(HINTED)
        self.assertEqual(code, 0, out)
        self.assertRegex(html, r'<div class="where"><span><a href="https://example.com/stop.py#L12-L17"><code>src/stop.py:12-17</code></a></span>')
        self.assertRegex(html, r'data-n="13"></span><span class="t" style="--i:4">    <span class="hit"><span class="f">ask</span>\(child\)</span></span></span>\n<div class="note" data-h="1" style="--at:4">')
        self.assertEqual(html.count('class="note"'), 2)

    def test_the_check_reads_the_hints_in_the_order_of_the_text(self):
        for text in (HINTED, HINTED.replace("1. `ask(child)` is the polite way.\n2. `kill", "1. `if wait(child, 5):` waits.\n2. `ask").replace("ask(child)` ends", "ask(child)` starts")):
            self.render(text)
            code, out = run(C, self.page, self.text, "--no-measure")
            self.assertEqual(code, 0, out)

    def test_a_colour_that_starts_inside_a_word_is_no_difference(self):
        self.render("# T\n\n```sh\necho a#b # c\nx=1\n```\n\n```js\nconst s = `a ${b} c`; // d\n```\n")
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0, out)

    def test_only_a_line_with_a_hint_has_the_colours_of_its_language(self):
        html = self.render(HINTED.replace("1. `ask(child)`", "1. `if wait(child, 5):`"))[2]
        lines = dict(re.findall(r'data-n="(\d+)"></span><span class="t"[^>]*>(.*?)</span></span>\n', html))
        self.assertIn('<span class="hit"><span class="k">if</span> <span class="f">wait</span>(child, <span class="n">5</span>):</span>', lines["14"])
        self.assertEqual(lines["12"], "def stop(child):")
        self.assertEqual(lines["15"].strip(), "return True")

    def test_names_that_are_set_or_called_have_a_colour(self):
        self.assertEqual([("a", "k"), ("'x'", "s")], [("a: 'x'"[a:b], k) for a, b, k in B.paint("a: 'x'", "yaml")])
        self.assertEqual([('"a"', "k"), ('"b"', "s")], [('{"a": "b"}'[a:b], k) for a, b, k in B.paint('{"a": "b"}', "json")])
        self.assertEqual([("go", "f"), ("1", "n")], [("go(1)"[a:b], k) for a, b, k in B.paint("go(1)", "py")])

    def test_a_hint_that_fits_no_line_stops_the_page(self):
        code, out, html = self.render(HINTED.replace("`kill(child)`", "`kill(kid)`"))
        self.assertEqual(code, 1)
        self.assertIn("hint 2 opens with `kill(kid)`", out)

    def test_words_after_the_language_are_refused(self):
        code, out, html = self.render("# T\n\n```python src/a.py\nx = 1\n```\n")
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 3: words after the language", out)

    def test_a_label_that_names_other_lines_is_warned_by_both_scripts(self):
        code, out, html = self.render(HINTED.replace("12-17", "12-20"))
        self.assertEqual(code, 0)
        self.assertIn("WARN line 5: the label says lines 12-20 and the block shows 6", out)
        self.assertNotIn("data-n=", html)
        code, out = run(C, self.page, self.text, "--no-measure")
        self.assertEqual(code, 0)
        self.assertIn("WARN code line 5", out)

    def test_a_diff_is_tinted_and_counted_and_a_command_stands_out(self):
        code, out, html = self.render("# T\n\n`a.py`\n\n```diff\n@@ -1,2 +1,2 @@\n x\n-y = 1\n+y = 2\n```\n\n```console\n$ make\nok\n```\n")
        self.assertIn('data-add="+1" data-del="−1"', html)
        self.assertIn('class="l add"', html)
        self.assertIn('class="l cmd"', html)
        self.assertEqual(run(C, self.page, self.text, "--no-measure")[0], 0)

    WALK = "# T\n\nOne run.\n\n## Before\n\nRead this.\n\n" + "".join(f"## {n}. Stop `s{n}`\n\nHere.\n\n```python\nx = {n}\n```\n\n" for n in (1, 2, 3)) + "## After\n\nEnd.\n"

    def test_a_walk_lists_its_stops_once_and_says_at_each_how_many_there_are(self):
        code, out, html = self.render(self.WALK)
        self.assertEqual(html.count('class="stops"'), 1)
        self.assertLess(html.index("Read this."), html.index('class="stops"'))
        self.assertLess(html.index('class="stops"'), html.index('<h2 id="1-stop-s1">'))
        self.assertLess(html.index('<h2 id="3-stop-s3">'), html.index("After</h2>"))
        self.assertEqual(re.findall(r'data-of="/3">(\d)</span>', html), ["1", "2", "3"])
        code, out = run(C, self.page, self.text)
        self.assertEqual(code, 0, out)          # the list is no part of the text's words, and fits on a phone

    def test_numbered_headings_that_are_no_walk_get_no_list(self):
        for text in (self.WALK.replace("## 2.", "## 4."), self.WALK.replace("```python", "").replace("```", ""), self.WALK.replace("## 3. ", "## ")):
            self.assertNotIn('<nav class="stop', self.render(text)[2])

    def test_a_diff_with_no_path_at_its_head_is_warned(self):
        diff = "```diff\n-y = 1\n+y = 2\n```\n"
        self.assertIn("WARN line 5: a diff with no path", self.render("# T\n\nMake this change today, in both of the services:\n\n" + diff)[1])
        self.assertNotIn("WARN", self.render("# T\n\n`a.py`:\n\n" + diff)[1])

    def test_a_diff_with_hints_on_unchanged_lines_only_is_warned(self):
        text = "# T\n\n`a.py`:\n\n```diff\n try:\n-y = 1\n+y = 2\n```\n\n1. `%s` is it.\n"
        self.assertIn("every hint of this diff is on an unchanged line", self.render(text % "try:")[1])
        self.assertNotIn("WARN", self.render(text % "y = 2")[1])

    def test_an_item_that_is_the_piece_alone_colours_its_line_and_draws_no_bubble(self):
        code, out, html = self.render(HINTED.replace("1. `ask(child)` is the polite way.", "1. `ask(child)`"))
        self.assertIn('<span class="hit"><span class="f">ask</span>(child)</span>', html)
        self.assertRegex(html, r'<div class="note" data-h="1" style="--at:4" hidden>')
        self.assertRegex(html, r'<div class="note" data-h="2" style="--at:4"><code>')
        code, out = run(C, self.page, self.text)
        self.assertEqual(code, 0, out)
        for item, said in (("`a`", True), ("**`a`**.", True), ("`a` and `b`", False), ("`a` asks", False), ("asks", False)):
            self.assertEqual(B.bare(item), said, item)

    def test_a_change_made_twice_is_coloured_twice_with_one_bubble(self):
        html = self.render("# T\n\n`a.py`:\n\n```diff\n+ask(A, B)\n wait(A, B)\n+kill(A, B)\n```\n\n1. `A, B` catches both.\n")[2]
        self.assertEqual(re.findall(r'<span class="(l [^"]*)">', html), ["l add on", "l add on"])
        self.assertEqual(html.count('class="note"'), 1)

    def test_the_line_that_opens_a_call_is_coloured_with_its_hinted_part(self):
        body = ["prompt = build(goal,", "               notes,  # (", "               last(run))", "send(prompt)"]
        self.assertEqual(B.openers([(2, 15, 19)], body, "python"), [0])
        self.assertEqual(B.openers([(3, 0, 4)], body, "python"), [])
        self.assertEqual(B.openers([(1, 2, 5)], ["it('works', () => {", "  run();", "});"], "js"), [])
        self.assertEqual(B.openers([(1, 2, 5)], ["wait({", "  sha,", "});"], "js"), [0])
        self.assertEqual(B.openers([(1, 2, 5)], ["command: [", "  a,", "]"], "yaml"), [])

    def test_a_change_made_twice_beside_other_changes_is_coloured_twice(self):
        body = ["-with quiet(Gone):  # was gone", "+with quiet(Gone, Denied):  # gone or dead", " kill()", "-with quiet(Gone):", "+with quiet(Gone, Denied):"]
        k = body[1].index("Denied")
        self.assertEqual([t[0] for t in B.twins([(1, k, len(body[1]))], body)], [4])

    def test_a_block_that_is_mostly_coloured_is_warned(self):
        body = "\n".join(f"x{i} = {i}" for i in range(8))
        text = f"# T\n\n`a.py`:\n\n```python\n{body}\n```\n\n"
        self.assertIn("5 of the 8 lines are coloured", self.render(text + "".join(f"{i + 1}. `x{i} = {i}`\n" for i in range(5)))[1])
        self.assertNotIn("WARN", self.render(text + "".join(f"{i + 1}. `x{i} = {i}`\n" for i in range(4)))[1])

    def test_the_colon_of_a_label_is_not_shown_at_the_head(self):
        html = self.render("# T\n\n**Avoid:**\n\n```js\na\n```\n")[2]
        self.assertIn('<div class="where no"><span><strong>Avoid</strong></span></div>', html)
        self.assertEqual(run(C, self.page, self.text, "--no-measure")[0], 0)

    def test_a_hint_whose_code_holds_stars_still_has_a_first_sentence(self):
        html = self.render("# T\n\n`a.py:1`\n\n```python\nx = 2 ** n\n```\n\n1. `2 ** n` doubles. It never stops.\n")[2]
        self.assertIn('doubles.<span class="rest"> It never stops.</span>', html)

    @unittest.skipUnless(HAS_BROWSER, "playwright is not installed")
    def test_the_piece_a_hint_is_about_is_never_cut_off(self):
        from playwright.sync_api import sync_playwright
        self.render("# T\n\n`a.py:1`\n\n```python\ncall(" + "argument, " * 20 + "last=1)\n```\n\n1. `last=1` ends it.\n")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for width in (360, 800, 1400):
                page = browser.new_page(viewport={"width": width, "height": 800})
                page.goto(self.page.resolve().as_uri())
                hit, box = page.evaluate("['.hit', 'main pre'].map(s => document.querySelector(s).getBoundingClientRect().right)")
                self.assertLessEqual(hit, box, width)
            browser.close()

    @unittest.skipUnless(HAS_BROWSER, "playwright is not installed")
    def test_the_tip_of_a_bubble_is_under_its_piece_or_is_not_drawn(self):
        from playwright.sync_api import sync_playwright
        far = "call(first, " + "argument, " * 9 + "middle, " + "argument, " * 30 + ")"
        self.render(f"# T\n\n`a.py:1-4`\n\n```python\nif held: return early({'x, ' * 60})\n    ask(child)\n{far}\n{'y = 1;  ' * 7}z = 2\n```\n\n"
                    "1. `if held: return early` is first.\n2. `ask(child)` asks.\n3. `middle` is far in.\n4. `z = 2` ends.\n")
        look = """() => [...document.querySelectorAll('.note')].map(n => { const h = n.previousElementSibling.querySelector('.hit').getBoundingClientRect(),
            b = n.getBoundingClientRect(), tip = b.left + parseFloat(n.style.getPropertyValue('--tip')) + 6;
            return [n.classList.contains('far'), h.left <= tip && tip <= Math.min(h.right, h.left + 60), b.top - h.bottom < 12]; })"""
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for width in (360, 800, 1400):
                page = browser.new_page(viewport={"width": width, "height": 800})
                page.goto(self.page.resolve().as_uri())
                seen = page.evaluate(look)
                self.assertEqual(seen[:2], [[False, True, True]] * 2, width)
                for one in seen[2:]:
                    self.assertTrue(one[0] or one[1:] == [True, True], width)
                end = page.evaluate("""() => { const pre = document.querySelector('.noted pre'), r = document.createRange();
                    r.selectNodeContents(pre.querySelector('.l.on .t')); pre.scrollLeft = 1e6;
                    return [r.getBoundingClientRect().right, pre.getBoundingClientRect().right]; }""")
                self.assertLessEqual(end[0], end[1] + 1, f"the end of a line kept to one row can be scrolled to, {width}")
            browser.close()

    def test_two_labelled_blocks_are_a_pair_and_a_sentence_between_parts_them(self):
        pair = "# T\n\nBefore:\n\n```js\na\n```\n\nAfter:\n\n```js\nb\n```\n"
        self.assertIn('class="pair"', self.render(pair)[2])
        self.assertNotIn('class="pair"', self.render(pair.replace("After:", "It then became shorter.\n\nAfter:"))[2])

    def test_markup_in_code_is_shown_and_not_run(self):
        html = self.render('# T\n\n`a.html:1`\n\n```html\n<b onclick="x()">&amp;</b>\n```\n\n1. `<b onclick="x()">` is a button.\n')[2]
        self.assertIn('&lt;b onclick="x()"&gt;', html)
        self.assertNotIn("<b onclick", html)

    def test_a_place_at_the_end_of_the_sentence_above_numbers_the_lines(self):
        html = self.render("# T\n\nIt then looks at the clock ([`src/a.py:20-21`](https://x.y/a.py)):\n\n```python\n        a = 1\n        b = 2\n```\n")[2]
        self.assertIn('data-n="21"', html)
        self.assertNotIn('<div class="where', html)
        self.assertIn('--i:0">a = ', html)       # the indent both lines share is not shown
        code, out, html = self.render("# T\n\nThe one line that decides this stands in `src/a.py:20-29`:\n\n```python\na = 1\n```\n")
        self.assertNotIn("data-n=", html)
        self.assertNotIn("WARN", out)

    def test_hints_out_of_the_order_of_their_lines_are_warned(self):
        code, out, html = self.render(HINTED.replace("1. `ask(child)`", "1. `if wait(child, 5):`").replace("2. `kill(child)`", "2. `ask(child)`"))
        self.assertEqual(code, 0)
        self.assertIn("not in the order of their lines", out)

    def test_a_block_nobody_reads_through_is_warned(self):
        self.assertIn("a block of 41 lines", self.render("# T\n\n```js\n" + "a()\n" * 41 + "```\n")[1])
        self.assertNotIn("WARN", self.render("# T\n\n```js\n" + "a()\n" * 40 + "```\n")[1])

    def test_a_longer_fence_holds_a_shorter_one(self):
        code, out, html = self.render("# T\n\n````markdown\n```js\na\n```\n````\n\nAfter it.\n")
        self.assertIn("<p>After it.</p>", html)
        self.assertEqual(run(C, self.page, self.text, "--no-measure")[0], 0)

    def test_every_example_of_the_reference_renders_as_it_says(self):
        ref = (SKILLS / "render-page/references/code.md").read_text()
        shown = re.findall(r"````markdown\n(.*?)\n````", ref, re.S)
        self.assertEqual(len(shown), 4)
        for example, marks in zip(shown, ('class="note"', 'class="l add on"', 'class="pair"', 'class="l cmd"')):
            code, out, html = self.render("# T\n\n" + example + "\n")
            self.assertEqual(code, 0, out)
            self.assertNotIn("WARN", out)
            self.assertTrue(marks in html, marks)
            self.assertEqual(run(C, self.page, self.text, "--no-measure")[0], 0)
        code, out = run("render-page/scripts/render.py", SKILLS / "render-page/references/code.md", "-o", self.page)
        self.assertEqual(code, 0, out)

    def test_an_ordinary_block_with_a_list_after_it_stays_one(self):
        html = self.render("# T\n\nRun it like this and wait:\n\n```\ngo\n```\n\n1. Read the end.\n2. Stop.\n")[2]
        self.assertIn("<ol>", flat(html))
        self.assertNotIn('class="card', html)

    def test_hints_of_which_none_fits_are_warned_of_and_stay_a_list(self):
        block = "# T\n\nIt asks the child to stop:\n\n```python\nask(child)\nwait(child)\n```\n\n"
        code, out, html = self.render(block + "1. `ask(kid)` asks first.\n2. **`kill(kid)`** comes last.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN line 10: ", out)
        self.assertIn("`ask(kid)`", out)
        self.assertIn("<ol>", flat(html))
        self.assertNotIn("WARN", self.render(block + "1. Run `make`.\n2. Read the end.\n")[1])                    # an ordinary list
        self.assertNotIn("WARN", self.render(block + "1. `make` builds it.\n2. Then read the end.\n")[1])         # not every item opens with code
        self.assertNotIn("WARN", self.render(block + "Then do this:\n\n1. `make` builds it.\n2. `go` runs it.\n")[1])  # a sentence in between


@unittest.skipUnless(HAS_BROWSER, "playwright is not installed")
class Measured(Folder):
    def test_a_blank_line_keeps_its_height_and_every_code_starts_at_one_edge(self):
        from playwright.sync_api import sync_playwright
        self.render("# T\n\n```console\n$ go\n\nbad 3\nend\n```\n\n1. `bad 3` is it.\n")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 900, "height": 700})
            page.goto(self.page.resolve().as_uri())
            rows = page.evaluate("[...document.querySelectorAll('.l')].map(l => [l.getBoundingClientRect().height, l.querySelector('.t').getBoundingClientRect().left])")
            browser.close()
        self.assertTrue(all(h > 15 for h, _ in rows), rows)
        self.assertEqual(len({round(x) for _, x in rows}), 1, rows)


if __name__ == "__main__":
    unittest.main()
