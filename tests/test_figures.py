import importlib.util
import re
import tempfile
import unittest
from pathlib import Path

from util import LIVE, SKILLS, STILL, run

F = "draw-figures/scripts/figures.py"
CLAIM = "Before the fix 3 of 8 checks passed, after it all 8 pass."
TEXT = f"# Title\n\nThe fix changed the checks.\n\nFigure: {CLAIM}\n\nMore text.\n"
GOOD = f'''<svg xmlns="http://www.w3.org/2000/svg" id="fig-1" viewBox="0 0 320 120" role="img"
     aria-label="{CLAIM}">
  <defs><style>
    #fig-1 .lbl {{ font-size: 12px; }}
  </style></defs>
  <rect x="24" y="40" width="112" height="20" rx="4" style="fill:var(--bg); stroke:var(--border)"/>
  <rect x="24" y="40" width="42" height="20" rx="4" style="fill:var(--error)"/>
  <text class="lbl" x="24" y="84">3 of 8 pass</text>
  <rect x="184" y="40" width="112" height="20" rx="4" style="fill:var(--ok)"/>
  <text class="lbl" x="184" y="84">all 8 pass</text>
</svg>
'''
BRIEF = f"""# Figure brief: text.md

text: text.md
canvas: 320 wide
palette: --ok pass, --error fail

## fig-1
claim: {CLAIM}
shape: the Gap
data: before 3 of 8, after 8 of 8 (text.md:5)
constraints: one track width for both states
"""
HAS_BROWSER = importlib.util.find_spec("playwright") is not None


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.text = self.root / "text.md"
        self.figs = self.root / "figures" / "text"
        self.figs.mkdir(parents=True)
        self.text.write_text(TEXT)

    def tearDown(self):
        self.tmp.cleanup()

    def draw(self, svg=GOOD, brief=BRIEF, name="fig-1.svg"):
        (self.figs / name).write_text(svg)
        if brief is not None:
            (self.figs / "brief.md").write_text(brief)

    def check(self, *more):
        return run(F, "check", self.text, "--no-measure", *more)

    def last(self, out):
        return out.strip().split("\n")[-1]


class Marks(Folder):
    def test_marks_makes_the_folder_the_figures_go_into(self):
        self.figs.rmdir()
        run(F, "marks", self.text)
        self.assertTrue(self.figs.is_dir())

    def test_marks_lists_each_mark_with_its_file(self):
        code, out = run(F, "marks", self.text)
        self.assertEqual(code, 0, out)
        self.assertIn("fig-1", out)
        self.assertIn("line 5", out)
        self.assertIn("figures/text/fig-1.svg", out)
        self.assertIn(CLAIM, out)
        self.assertEqual(self.last(out), "1 mark, 0 drawn.")

    def test_a_figure_line_inside_a_code_fence_is_not_a_mark(self):
        self.text.write_text("# Title\n\n```\nFigure: This is an example of a mark.\n```\n")
        code, out = run(F, "marks", self.text)
        self.assertEqual(self.last(out), "0 marks, 0 drawn.")

    def test_marks_are_numbered_in_the_order_they_stand(self):
        self.text.write_text(TEXT + "\nFigure: A second claim stands lower in the text.\n")
        code, out = run(F, "marks", self.text)
        self.assertRegex(out, r"fig-2\s+line 9")
        self.assertEqual(self.last(out), "2 marks, 0 drawn.")


class Brief(Folder):
    def test_brief_writes_a_block_for_each_mark_with_its_sentence(self):
        code, out = run(F, "brief", self.text)
        self.assertEqual(code, 0, out)
        brief = (self.figs / "brief.md").read_text()
        self.assertIn("## fig-1", brief)
        self.assertIn(f"claim: {CLAIM}", brief)
        for field in ("shape:", "data:", "constraints:", "canvas:", "palette:"):
            self.assertIn(field, brief)

    def test_brief_keeps_what_was_filled_and_follows_a_changed_mark(self):
        self.draw()
        self.text.write_text(TEXT.replace("all 8 pass", "all 8 of them pass"))
        code, out = run(F, "brief", self.text)
        brief = (self.figs / "brief.md").read_text()
        self.assertIn("shape: the Gap", brief)
        self.assertIn("claim: Before the fix 3 of 8 checks passed, after it all 8 of them pass.", brief)
        self.assertNotIn(f"claim: {CLAIM}", brief)

    def test_brief_strips_markdown_from_the_claim(self):
        self.text.write_text("# T\n\nFigure: The **guard** in `retry.py` stops [a third try](https://example.com).\n")
        run(F, "brief", self.text)
        self.assertIn("claim: The guard in retry.py stops a third try.", (self.figs / "brief.md").read_text())


class Check(Folder):
    def test_a_complete_figure_passes(self):
        self.draw(GOOD.replace("</svg>", "".join(f'<text class="lbl" x="10" y="{100 + i}">all 8 pass</text>' for i in range(5)) + "</svg>"))
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.last(out), "OK: nothing to fix. Checked: 1 mark, sizes not measured.")
        self.assertNotRegex(out, r"\b[a-z_]+=\w")

    def test_a_mark_with_no_file_is_a_problem(self):
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM fig-1: not-drawn", out)

    def test_what_place_writes_is_no_finding(self):
        """The sentence, the id, the role, the namespace, the size and names of its own: for a figure that reads tokens too."""
        self.draw(GOOD.replace("after it all 8 pass.", "then all pass.").replace(' xmlns="http://www.w3.org/2000/svg"', ' width="640" height="240"')
                  .replace(' role="img"', "").replace(' id="fig-1"', "").replace("#fig-1 .lbl", ".lbl").replace('<rect x="184"', '<rect id="after" x="184"'))
        code, out = self.check()
        self.assertNotRegex(out, "PROBLEM|WARN")
        self.assertEqual(code, 0, out)
        self.assertEqual(run(F, "place", self.text)[0], 0)
        svg = (self.figs / "fig-1.svg").read_text()
        for piece in ('xmlns="http://www.w3.org/2000/svg"', 'id="fig-1"', 'role="img"', f'aria-label="{CLAIM}"', 'width="320" height="120"',
                      "#fig-1 .lbl {", 'id="fig-1-after"', "<style data-tokens"):
            self.assertIn(piece, svg)
        self.assertNotIn("data-ground", svg)
        self.assertNotIn("data-own", svg)

    def test_a_typed_colour_is_a_problem(self):
        for bad in ('style="fill:#3f7d5c"', 'fill="green"', 'style="stroke: rgb(1,2,3)"'):
            self.draw(GOOD.replace('style="fill:var(--ok)"', bad))
            code, out = self.check()
            self.assertIn("PROBLEM fig-1: raw-color", out, bad)

    def test_keywords_that_are_no_colour_pass(self):
        self.draw(GOOD.replace('style="fill:var(--ok)"', 'fill="none" style="stroke:currentColor"'))
        code, out = self.check()
        self.assertNotIn("raw-color", out)

    def test_a_colour_that_does_not_follow_the_screen_is_a_problem(self):
        for bad in (GOOD.replace("#fig-1 .lbl { font-size: 12px; }", "#fig-1 .lbl { font-size: 12px; } #fig-1 { --ok: #ff0000; --text: black; }"),
                    GOOD.replace('style="fill:var(--ok)"', 'style="--x: red; fill: var(--x)"'),
                    GOOD.replace('style="fill:var(--ok)"', 'style="fill:color-mix(in srgb, red 60%, white)"'),
                    GOOD.replace('role="img"', 'role="img" style="background:white"'),
                    GOOD.replace('style="fill:var(--ok)"', 'style="fill:var(--green)"')):
            self.draw(bad)
            code, out = self.check()
            self.assertIn("PROBLEM fig-1: raw-color", out, bad)
            self.assertEqual(code, 1, out)

    def test_a_token_mix_and_a_token_kept_in_a_property_of_the_figure_pass(self):
        for good in ('style="fill:color-mix(in srgb, var(--ok) 12%, var(--surface))"', 'style="--x: var(--ok); fill: var(--x)"',
                     'style="fill:var(--ok-zone)"'):
            self.draw(GOOD.replace('style="fill:var(--ok)"', good))
            code, out = self.check()
            self.assertNotIn("raw-color", out, good)

    def test_a_media_query_in_the_figure_is_a_problem(self):
        self.draw(GOOD.replace("#fig-1 .lbl { font-size: 12px; }",
                               "@media (prefers-color-scheme: dark) { #fig-1 .lbl { font-size: 12px; } }"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: at-rule", out)

    def test_code_the_text_does_not_have_is_listed_and_a_plain_word_is_not(self):
        self.draw(GOOD.replace(">all 8 pass<", ">all 8 pass in staging, run_all()<"))
        code, out = self.check()
        self.assertIn("NOTE fig-1: new-names", out)
        self.assertIn("run_all()", out)
        self.assertNotIn("staging", out)
        self.assertEqual(code, 0, out)

    def test_a_number_the_text_does_not_have_is_a_problem(self):
        self.draw(GOOD.replace(">3 of 8 pass<", ">3 of 8 pass in 42 ms<"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: new-numbers", out)
        self.assertIn("42", out)

    def test_a_word_in_the_figures_block_of_the_brief_passes(self):
        self.draw(GOOD.replace(">all 8 pass<", ">all 8 pass in staging<"),
                  BRIEF.replace("after 8 of 8", "after 8 of 8 in staging"))
        code, out = self.check()
        self.assertNotIn("new-words", out)
        self.assertEqual(code, 0, out)

    def test_a_number_in_a_source_pointer_allows_nothing(self):
        self.draw(GOOD.replace(">3 of 8 pass<", ">3 of 8 pass, 5<"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: new-numbers", out)

    def test_a_number_of_the_brief_that_is_not_drawn_is_a_problem(self):
        self.draw(brief=BRIEF.replace("after 8 of 8", "after 8 of 8, 17 skipped"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: value-not-drawn", out)
        self.assertIn("17", out)

    def test_a_figure_needs_no_brief(self):
        self.draw(brief=None)
        code, out = self.check()
        self.assertNotIn("brief", out)
        self.assertEqual(code, 0, out)

    def test_a_new_number_is_a_problem_without_a_brief_too(self):
        self.draw(GOOD.replace(">3 of 8 pass<", ">3 of 8 pass in 42 ms<"), brief=None)
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: new-numbers", out)
        self.assertIn("42", out)

    def test_a_number_corrected_in_a_placed_mark_no_longer_passes_in_the_drawing(self):
        """The image line that `place` wrote still holds the old sentence: it is not the text's word."""
        for svg, tier in ((FREE, "WARN"), (GOOD, "PROBLEM")):
            self.text.write_text(TEXT)
            self.draw(svg, brief=None)
            self.assertEqual(run(F, "place", self.text)[0], 0)
            self.assertNotIn("new-numbers", self.check()[1])
            self.text.write_text(self.text.read_text().replace(f"Figure: {CLAIM}", f"Figure: {CLAIM.replace('3 of 8', '5 of 8')}"))
            self.assertIn(f"{tier} fig-1: new-numbers the text does not have: 3.", self.check()[1])
            self.assertIn(f"{tier} fig-1: new-numbers the text does not have: 3.", run(F, "place", self.text)[1])

    def test_the_words_of_a_writers_own_picture_are_the_texts(self):
        self.text.write_text(TEXT + "\n![The run of 42 checks.](shots/run.png)\n")
        self.draw(FREE.replace("3 of 8 pass", "3 of 8 pass, 42 ran"), brief=None)
        self.assertNotIn("new-numbers", self.check()[1])

    def test_a_brief_with_an_empty_shape_is_a_problem(self):
        self.draw(brief=BRIEF.replace("shape: the Gap", "shape:"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: brief-incomplete", out)

    def test_a_brief_whose_claim_is_not_the_mark_is_a_problem(self):
        self.draw(brief=BRIEF.replace(CLAIM, "Something else is claimed here."))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: brief-claim-differs", out)

    def test_a_file_that_is_not_xml_is_a_problem(self):
        self.draw(GOOD.replace(">3 of 8 pass<", ">3 of 8 pass & more<"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: not-xml", out)

    def test_a_script_a_gradient_and_a_link_out_are_problems(self):
        self.draw(GOOD.replace("</svg>", '<script>1</script><linearGradient id="fig-1-g"/>'
                                         '<use href="https://example.com/x.svg#a"/></svg>'))
        code, out = self.check()
        self.assertIn("banned-element", out)
        self.assertIn("script", out)
        self.assertIn("linearGradient", out)
        self.assertIn("PROBLEM fig-1: external-ref", out)

    def test_what_would_run_or_fetch_in_a_page_is_a_problem(self):
        for root, inside, _ in LIVE:
            self.draw(GOOD.replace(' role="img"', ' role="img"' + root).replace("</svg>", inside + "</svg>"))
            code, out = self.check()
            self.assertEqual(code, 1, (root, inside, out))
        self.draw(GOOD.replace(' role="img"', ' role="img" onload="alert(1)"'))
        self.assertIn('PROBLEM fig-1: unsafe onload="alert(1)"', self.check()[1])
        code, out = run(F, "preview", self.text, "--out", self.root / "shots")
        self.assertIn("nothing to show", out)

    def test_what_stands_still_in_a_page_is_not_called_unsafe(self):
        for inside in STILL:
            self.draw(GOOD.replace("</svg>", inside + "</svg>"))
            self.assertNotIn("unsafe", self.check()[1], inside)

    def test_a_reference_to_an_id_that_is_not_there_is_a_problem(self):
        self.draw(GOOD.replace('rx="4" style="fill:var(--ok)"', 'rx="4" style="fill:var(--ok)" marker-end="url(#fig-1-arrow)"'))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: unresolved-ref", out)

    def test_a_typed_font_is_a_problem(self):
        self.draw(GOOD.replace("font-size: 12px;", "font-size: 12px; font-family: Helvetica;"))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: typed-font", out)

    def test_small_text_and_a_wide_canvas_are_problems(self):
        self.draw(GOOD.replace("font-size: 12px", "font-size: 8px").replace('viewBox="0 0 320 120"', 'viewBox="0 0 900 120"'))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: text-too-small", out)
        self.assertIn("PROBLEM fig-1: too-wide", out)

    def test_a_figure_file_with_no_mark_is_a_problem(self):
        self.draw()
        self.draw(GOOD.replace("fig-1", "fig-2"), name="fig-2.svg")
        code, out = self.check()
        self.assertIn("PROBLEM extra-file", out)
        self.assertIn("fig-2.svg", out)

    OTHER = "A request that fails is tried again, and then the caller gets the error."

    def two_placed(self, svg):
        self.text.write_text(TEXT + f"\nFigure: {self.OTHER}\n")
        self.draw(svg, None)
        self.draw(svg, None, "fig-2.svg")
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 0, out)

    def test_a_drawing_under_the_claim_of_another_mark_is_a_problem(self):
        for svg in (FREE, GOOD):
            self.two_placed(svg)
            text = self.text.read_text().replace(f"Figure: {CLAIM}", "Figure: @").replace(f"Figure: {self.OTHER}", f"Figure: {CLAIM}")
            self.text.write_text(text.replace("Figure: @", f"Figure: {self.OTHER}"))
            one, two = self.figs / "fig-1.svg", self.figs / "fig-2.svg"
            before = one.read_text()
            code, out = self.check()
            self.assertIn("PROBLEM fig-1: another-marks-drawing", out)
            self.assertIn("PROBLEM fig-2: another-marks-drawing", out)
            self.assertEqual(run(F, "place", self.text)[0], 1)
            self.assertEqual(one.read_text(), before)
            one.write_text(re.sub(r' aria-label="[^"]*"', "", before))                 # the maker says: drawn anew for this mark
            self.assertNotIn("fig-1: another-marks-drawing", self.check()[1])
            one.write_text(before)
            one.rename(self.figs / "x"), two.rename(one), (self.figs / "x").rename(two)
            code, out = self.check()
            self.assertNotIn("another-marks-drawing", out)
            self.assertEqual(code, 0, out)

    def test_a_label_its_maker_wrote_and_a_reworded_mark_are_no_finding(self):
        self.two_placed(FREE)
        self.draw(FREE.replace('aria-labelledby="t"', f'aria-label="{self.OTHER}"'), None)      # drawn anew, not placed yet
        self.text.write_text(self.text.read_text().replace(f"Figure: {self.OTHER}", "Figure: A request that fails is tried again, then the caller sees it."))
        code, out = self.check()
        self.assertEqual(self.last(out), "OK: nothing to fix. Checked: 2 marks, sizes not measured.")
        self.assertEqual(run(F, "place", self.text)[0], 0)
        self.assertIn('aria-label="A request that fails is tried again, then the caller sees it."', (self.figs / "fig-2.svg").read_text())

    def test_a_mark_that_now_claims_something_else_is_a_warning_until_it_is_placed(self):
        self.two_placed(FREE)
        self.text.write_text(self.text.read_text().replace(f"Figure: {self.OTHER}", "Figure: The nightly job reads the queue first."))
        code, out = self.check()
        self.assertIn("WARN fig-2: mark-rewritten", out)
        self.assertNotIn("fig-1: ", out)
        self.assertEqual(code, 0, out)
        self.assertEqual(run(F, "place", self.text)[0], 0)
        self.assertNotIn("mark-rewritten", self.check()[1])

    def test_a_drawing_whose_mark_moved_up_is_to_be_renamed_not_removed(self):
        self.two_placed(FREE)
        self.text.write_text(self.text.read_text().replace(f"Figure: {CLAIM}\n\n", ""))
        out = self.check()[1]
        self.assertRegex(out, r"PROBLEM extra-file fig-2\.svg .*rename it to fig-1\.svg")

    def test_a_mark_that_shares_its_paragraph_is_a_problem(self):
        self.draw()
        self.text.write_text(TEXT.replace(f"\n\nFigure: {CLAIM}\n\n", f"\nFigure: {CLAIM}\n\n"))
        code, out = self.check()
        self.assertIn("PROBLEM mark-not-alone", out)

    def test_a_mark_of_two_words_states_no_claim(self):
        self.text.write_text("# Title\n\nFigure: coverage chart\n")
        code, out = self.check()
        self.assertIn("PROBLEM mark-too-short", out)

    def test_a_text_with_no_marks_passes(self):
        self.text.write_text("# Title\n\nNo figure here.\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertTrue(self.last(out).startswith("OK: nothing to fix"), out)


class Place(Folder):
    def test_place_writes_the_tokens_the_size_and_an_image_line(self):
        self.draw()
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 0, out)
        svg = (self.figs / "fig-1.svg").read_text()
        self.assertIn("<style data-tokens", svg)
        self.assertIn("--ok:", svg)
        self.assertIn("prefers-color-scheme: dark", svg)
        self.assertRegex(svg, r'<svg[^>]*\swidth="320"')
        self.assertRegex(svg, r'<svg[^>]*\sheight="120"')
        text = self.text.read_text()
        self.assertIn(f"![{CLAIM}](figures/text/fig-1.svg)\n\nFigure: {CLAIM}\n", text)

    def test_place_twice_changes_nothing_more(self):
        self.draw()
        run(F, "place", self.text)
        svg, text = (self.figs / "fig-1.svg").read_text(), self.text.read_text()
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 0, out)
        self.assertEqual((self.figs / "fig-1.svg").read_text(), svg)
        self.assertEqual(self.text.read_text(), text)
        self.assertEqual(svg.count("<style data-tokens"), 1)
        self.assertEqual(text.count("![") , 1)

    def test_place_twice_finds_its_own_line_when_the_texts_name_holds_brackets(self):
        text, figs = self.root / "report (final).md", self.root / "figures" / "report (final)"
        text.write_text(TEXT)
        figs.mkdir()
        (figs / "fig-1.svg").write_text(GOOD)
        for _ in range(2):
            code, out = run(F, "place", text)
            self.assertEqual(code, 0, out)
            self.assertEqual(text.read_text().count(f"![{CLAIM}](<figures/report (final)/fig-1.svg>)\n"), 1)

    def test_a_placed_figure_still_passes_the_check_and_is_one_mark(self):
        self.draw()
        run(F, "place", self.text)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        code, out = run(F, "marks", self.text)
        self.assertEqual(self.last(out), "1 mark, 1 drawn.")

    def test_place_keeps_the_line_ends_of_the_text(self):
        """A text from Windows ends its lines with \\r\\n: only the lines of the picture may differ after `place`."""
        placed = TEXT.replace("Figure:", f"![{CLAIM}](figures/text/fig-1.svg)\n\nFigure:")
        for ends in (b"\r\n", b"\n"):
            self.text.write_bytes(TEXT.encode().replace(b"\n", ends))
            (self.figs / "fig-1.svg").write_bytes(GOOD.encode().replace(b"\n", ends))
            self.assertEqual(run(F, "place", self.text)[0], 0)
            self.assertEqual(self.text.read_bytes(), placed.encode().replace(b"\n", ends))
            svg = (self.figs / "fig-1.svg").read_bytes()
            self.assertEqual(svg.count(b"\r\n"), svg.count(b"\n") if ends == b"\r\n" else 0)

    def test_place_refuses_while_the_check_lists_problems(self):
        self.draw(GOOD.replace("var(--ok)", "#00ff00"))
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 1)
        self.assertIn("raw-color", out)
        self.assertNotIn("data-tokens", (self.figs / "fig-1.svg").read_text())
        self.assertNotIn("![", self.text.read_text())

    def test_the_image_line_follows_a_changed_mark(self):
        self.draw()
        run(F, "place", self.text)
        new = CLAIM.replace("all 8 pass", "all 8 of them pass")
        self.text.write_text(self.text.read_text().replace(f"Figure: {CLAIM}", f"Figure: {new}"))
        (self.figs / "fig-1.svg").write_text((self.figs / "fig-1.svg").read_text().replace(CLAIM, new))
        (self.figs / "brief.md").write_text(BRIEF.replace(CLAIM, new))
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 0, out)
        text = self.text.read_text()
        self.assertIn(f"![{new}](figures/text/fig-1.svg)", text)
        self.assertEqual(text.count("!["), 1)

    def test_the_image_line_of_a_figure_that_got_another_number_is_replaced(self):
        """A mark added above a placed one: the second mark's own line still names fig-1.svg."""
        self.draw(brief=None)
        run(F, "place", self.text)
        added = "The checks run after each push."
        self.text.write_text(self.text.read_text().replace("# Title\n", f"# Title\n\nFigure: {added}\n"))
        (self.figs / "fig-1.svg").rename(self.figs / "fig-2.svg")
        self.draw(brief=None)
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 0, out)
        want = (f"# Title\n\n![{added}](figures/text/fig-1.svg)\n\nFigure: {added}\n\nThe fix changed the checks.\n\n"
                f"![{CLAIM}](figures/text/fig-2.svg)\n\nFigure: {CLAIM}\n\nMore text.\n")
        self.assertEqual(self.text.read_text(), want)
        # a text that an earlier version of this script left with both lines is mended too
        self.text.write_text(want.replace(f"![{CLAIM}]", f"![{CLAIM}](figures/text/fig-1.svg)\n\n![{CLAIM}]"))
        self.assertEqual(run(F, "place", self.text)[0], 0)
        self.assertEqual(self.text.read_text(), want)

    def test_a_picture_of_the_writers_own_above_a_mark_stays(self):
        self.draw(brief=None)
        for own in ("![The old page.](shots/before.png)", "![A figure of another text.](figures/guide/fig-3.svg)"):
            self.text.write_text(TEXT.replace("Figure: ", f"{own}\n\nFigure: "))
            self.assertEqual(run(F, "place", self.text)[0], 0)
            self.assertIn(f"{own}\n\n![{CLAIM}](figures/text/fig-1.svg)\n\nFigure: ", self.text.read_text())


class Tokens(unittest.TestCase):
    """The ratios the colour reference states hold for the values in tokens.css."""

    def setUp(self):
        css = (SKILLS / "draw-figures/assets/tokens.css").read_text()
        light, dark = css.split("@media")
        self.light = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6});", light))
        self.dark = dict(self.light, **dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6});", dark)))

    @staticmethod
    def ratio(a, b):
        def lum(c):
            v = [x / 255 for x in c]
            v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
        hi, lo = sorted((lum(a), lum(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    @staticmethod
    def rgb(h):
        return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

    def mix(self, a, share, b):
        return tuple(round(x * share + y * (1 - share)) for x, y in zip(a, b))

    def test_every_ink_reads_on_the_ground_and_on_its_own_zone(self):
        for name, t in (("light", self.light), ("dark", self.dark)):
            ground, text = self.rgb(t["surface"]), self.rgb(t["text"])
            for hue in ("ok", "warn", "error", "muted", "info"):
                ink = self.mix(self.rgb(t[hue]), 0.38, text)
                zone = self.mix(self.rgb(t[hue]), 0.12, ground)
                self.assertGreaterEqual(self.ratio(ink, ground), 4.5, f"{name} {hue}-ink on the ground")
                self.assertGreaterEqual(self.ratio(ink, zone), 4.5, f"{name} {hue}-ink on its zone")

    def test_every_solid_hue_is_a_visible_mark_on_the_ground(self):
        for name, t in (("light", self.light), ("dark", self.dark)):
            for hue in ("ok", "warn", "error", "muted", "info"):
                self.assertGreaterEqual(self.ratio(self.rgb(t[hue]), self.rgb(t["surface"])), 3, f"{name} {hue}")

    def test_label_text_reads_on_the_ground(self):
        for name, t in (("light", self.light), ("dark", self.dark)):
            for ink in ("text", "text-dim", "muted"):
                self.assertGreaterEqual(self.ratio(self.rgb(t[ink]), self.rgb(t["surface"])), 4.5, f"{name} {ink}")


@unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
class Measured(Folder):
    def test_two_labels_drawn_on_top_of_each_other_are_a_problem(self):
        self.draw(GOOD.replace('<text class="lbl" x="184" y="84">', '<text class="lbl" x="30" y="86">'))
        code, out = run(F, "check", self.text)
        self.assertIn(", sizes measured.", out)
        self.assertIn("PROBLEM fig-1: text-collision", out)
        self.assertEqual(code, 1)

    def test_a_label_that_leaves_the_canvas_is_a_problem(self):
        self.draw(GOOD.replace('x="184" y="84">all 8 pass<', 'x="290" y="84">all 8 pass<'))
        code, out = run(F, "check", self.text)
        self.assertIn("PROBLEM fig-1: outside-viewbox", out)

    def test_a_complete_figure_passes_when_measured(self):
        self.draw()
        code, out = run(F, "check", self.text)
        self.assertIn(", sizes measured.", out)
        self.assertNotIn("PROBLEM", out)
        self.assertEqual(code, 0, out)

    def test_preview_writes_a_picture_for_a_light_and_a_dark_screen(self):
        self.draw()
        shots = self.root / "shots"
        code, out = run(F, "preview", self.text, "--out", shots)
        self.assertEqual(code, 0, out)
        light, dark = shots / "fig-1.png", shots / "fig-1-dark.png"
        self.assertTrue(light.exists() and dark.exists(), out)
        self.assertNotEqual(light.read_bytes(), dark.read_bytes())
        self.assertTrue((shots / "preview.html").exists())


class Shapes(Folder):
    def test_a_pie_with_no_number_on_its_slices_is_listed(self):
        self.draw(brief=BRIEF.replace("shape: the Gap", "shape: pie"), svg=GOOD.replace(' data-value="3" data-of="8"', "").replace(' data-value="8" data-of="8"', ""))
        code, out = self.check()
        self.assertIn("values-not-marked", out)


if __name__ == "__main__":
    unittest.main()


class ReferenceExamples(unittest.TestCase):
    """Every whole figure a reference shows passes the check it teaches."""

    WORDS = {"new-words", "new-numbers", "value-not-drawn", "value-not-in-text", "brief-incomplete"}  # an example has no text behind it

    def test_every_whole_figure_in_the_references_passes_the_check(self):
        import xml.etree.ElementTree as ET
        failed = []
        for ref in sorted((SKILLS / "draw-figures/references").glob("*.md")):
            for n, block in enumerate(re.findall(r"```xml\n(.*?)```", ref.read_text(), flags=re.S), 1):
                start = block.find("<svg")
                if start < 0 or "</svg>" not in block:
                    continue
                svg = re.sub(r"\bfig-\d+\b", "fig-1", block[start:block.rindex("</svg>") + 6])
                try:
                    claim = " ".join(ET.fromstring(svg).get("aria-label").split())
                except ET.ParseError as exc:
                    failed.append(f"{ref.name} example {n}: not XML ({exc})")
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    text = Path(tmp) / "text.md"
                    text.write_text(f"# Title\n\nSome text.\n\nFigure: {claim}\n")
                    figs = Path(tmp) / "figures" / "text"
                    figs.mkdir(parents=True)
                    (figs / "fig-1.svg").write_text(svg)
                    (figs / "brief.md").write_text(f"# Figure brief: text.md\n\n## fig-1\nclaim: {claim}\nshape: the Gap\ndata: as drawn\nconstraints: none\n")
                    _, out = run(F, "check", text)
                for line in out.splitlines():
                    kind = line.split(": ", 1)[-1].split(" ")[0]
                    if line.startswith("PROBLEM") and kind not in self.WORDS:
                        failed.append(f"{ref.name} example {n}: {line[:150]}")
        self.assertEqual(failed, [], "\n" + "\n".join(failed))


@unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
class RelativePaths(Folder):
    def test_the_check_measures_when_the_text_is_given_by_a_relative_path(self):
        self.draw()
        code, out = run(F, "check", "text.md", cwd=self.root)
        self.assertIn(", sizes measured.", out)
        self.assertEqual(code, 0, out)

    def test_preview_writes_pictures_into_a_relative_folder(self):
        self.draw()
        code, out = run(F, "preview", "text.md", "--out", "shots", cwd=self.root)
        self.assertTrue((self.root / "shots" / "fig-1.png").exists(), out)


class Width(Folder):
    def test_a_figure_as_wide_as_the_text_gets_no_warning(self):
        self.draw(GOOD.replace('viewBox="0 0 320 120"', 'viewBox="0 0 720 120"'))
        code, out = self.check()
        self.assertNotIn("wide", out)
        self.assertEqual(code, 0, out)


@unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
class TwoLabelsNearEachOther(Folder):
    NEAR = GOOD.replace('<text class="lbl" x="184" y="84">all 8 pass</text>',
                        '<text class="lbl" x="27" y="103">all 8 pass</text>')

    def test_two_labels_that_do_not_line_up_are_not_called_one_split_label(self):
        self.draw(self.NEAR)
        code, out = run(F, "check", self.text)
        self.assertNotIn("split-label", out)
        self.assertIn("NOTE fig-1: text-collision", out)
        self.assertIn("move", out)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_slanted_labels_are_measured_along_their_slant(self):
        def slanted(step):
            days = "".join(f'<text transform="translate({150 + i * step} 40) rotate(-45)" text-anchor="end">{day}</text>'
                           for i, day in enumerate(("Monday", "Tuesday", "Wednesday", "Thursday")))
            self.draw(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 160" font-family="sans-serif" font-size="14">{days}</svg>', None)
            return run(F, "check", self.text)
        code, out = slanted(40)                 # the upright boxes around them overlap, the labels do not
        self.assertIn(", sizes measured.", out)
        self.assertNotIn("text-collision", out)
        self.assertEqual(code, 0, out)
        code, out = slanted(12)                 # here each label lies on the one before it
        self.assertIn("PROBLEM fig-1: text-collision", out)

    def test_two_lines_on_one_x_are_no_warning(self):
        self.draw(self.NEAR.replace('x="27" y="103"', 'x="24" y="103"'))
        code, out = run(F, "check", self.text)
        self.assertNotRegex(out, "PROBLEM|WARN")


class DrawnValues(Folder):
    """A mark that carries its number as data-value is drawn in proportion to it."""

    BARS = GOOD.replace('width="42" height="20" rx="4" style="fill:var(--error)"', 'width="42" height="20" rx="4" data-value="3" style="fill:var(--error)"') \
               .replace('<rect x="184" y="40" width="112"', '<rect x="184" y="40" data-value="8" width="112"')

    def kinds(self, out):
        return [l.split(": ", 1)[1].split(" ")[0] for l in out.splitlines() if l.startswith(("PROBLEM", "WARN"))]

    def test_bars_in_proportion_to_their_values_pass(self):
        self.draw(self.BARS)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("value-", out)

    def test_a_bar_out_of_proportion_is_a_problem(self):
        self.draw(self.BARS.replace('width="42" height="20" rx="4" data-value="3"', 'width="70" height="20" rx="4" data-value="3"'))
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: value-mismatch", out)
        self.assertEqual(code, 1)

    def test_a_share_is_measured_against_its_track(self):
        share = self.BARS.replace('data-value="3"', 'data-value="3" data-of="8"').replace(' data-value="8"', "")
        self.draw(share)
        self.assertNotIn("value-", self.check()[1])
        self.draw(share.replace('width="42" height="20" rx="4" data-value="3"', 'width="56" height="20" rx="4" data-value="3"'))
        self.assertIn("PROBLEM fig-1: value-mismatch", self.check()[1])

    def test_a_value_the_text_does_not_have_is_a_problem(self):
        self.draw(self.BARS.replace('data-value="3"', 'data-value="5"'))
        self.assertIn("PROBLEM fig-1: value-not-in-text", self.check()[1])

    RING = '<circle cx="160" cy="100" r="10" fill="none" style="stroke:var(--ok)" data-value="3" data-of="8" stroke-dasharray="%s"/>\n</svg>'

    def test_a_ring_is_filled_to_its_share(self):
        # r=10: the circle is 2 x pi x 10 = 62.83 long, and 3 of 8 of it is 23.56
        self.draw(GOOD.replace("</svg>", self.RING % "23.562 39.270"))
        self.assertNotIn("value-", self.check()[1])
        self.draw(GOOD.replace("</svg>", self.RING % "50 100"))
        self.assertIn("PROBLEM fig-1: value-mismatch", self.check()[1])

    def test_a_ring_is_measured_against_its_circle_not_its_gap(self):
        self.draw(GOOD.replace("</svg>", self.RING % "37.5 100"))     # 37.5 of 62.83: drawn 60% full for 3 of 8
        out = self.check()[1]
        self.assertIn("PROBLEM fig-1: value-mismatch", out)
        self.assertIn("60%", out)
        self.draw(GOOD.replace("</svg>", self.RING.replace('r="10"', 'r="10" pathLength="100"') % "37.5 100"))
        self.assertNotIn("value-", self.check()[1])

    def test_two_bars_of_one_length_pass_only_for_one_value(self):
        same = self.BARS.replace('width="42" height="20" rx="4" data-value="3"', 'width="112" height="20" rx="4" data-value="3"')
        self.draw(same)
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: value-mismatch", out)
        self.assertNotIn("value-scale-unclear", out)
        self.assertEqual(code, 1, out)
        self.draw(same.replace('data-value="3"', 'data-value="8"'))
        self.assertNotIn("value-", self.check()[1])

    PIE_CLAIM = "Of the 40 hours, 22 went to planned work, 12 to incidents and 6 to meetings."
    PIE = f'''<svg xmlns="http://www.w3.org/2000/svg" id="fig-1" viewBox="0 0 360 200" role="img"
     aria-label="{PIE_CLAIM}">
  <g transform="translate(100 100) rotate(-90)" style="fill:none; stroke-width:80">
    <circle r="40" pathLength="100" stroke-dasharray="55 100" stroke-dashoffset="%s" data-value="22" data-of="40" style="stroke:var(--info)"/>
    <circle r="40" pathLength="100" stroke-dasharray="30 100" stroke-dashoffset="%s" data-value="12" data-of="40" style="stroke:var(--warn)"/>
    <circle r="40" pathLength="100" stroke-dasharray="15 100" stroke-dashoffset="%s" data-value="6" data-of="40" style="stroke:var(--muted)"/>
  </g>
  <text x="226" y="80" font-size="14">22 planned work</text>
  <text x="226" y="104" font-size="14">12 incidents</text>
  <text x="226" y="128" font-size="14">6 meetings</text>
</svg>
'''

    def test_the_slices_of_a_pie_lie_side_by_side(self):
        self.text.write_text(f"# Title\n\nWhere the hours went.\n\nFigure: {self.PIE_CLAIM}\n")
        brief = f"# Figure brief: text.md\n\n## fig-1\nclaim: {self.PIE_CLAIM}\nshape: pie\ndata: 22 planned work, 12 incidents, 6 meetings (text.md:5)\nconstraints:\n"
        self.draw(self.PIE % (0, -55, -85), brief)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("value-", out)
        self.draw(self.PIE % (0, 0, 0), brief)                      # every slice starts at the top: they overlap
        code, out = self.check()
        self.assertIn("PROBLEM fig-1: value-mismatch", out)
        self.assertIn("stroke-dashoffset", out)
        self.assertEqual(code, 1, out)

    def test_cells_are_counted(self):
        def cells(on):
            mark = ' data-on=""'  # no backslash inside an f-string's braces before Python 3.12
            row = "".join(f'<rect x="{24 + i * 10}" y="100" width="8" height="8"{mark if i < on else ""} style="fill:var(--ok)"/>' for i in range(8))
            return GOOD.replace("</svg>", f'<g data-value="3" data-of="8">{row}</g>\n</svg>')
        self.draw(cells(3))
        self.assertNotIn("value-", self.check()[1])
        self.draw(cells(4))
        self.assertIn("PROBLEM fig-1: value-mismatch", self.check()[1])

    def test_a_limit_line_stands_at_its_value(self):
        line = '<line x1="%s" y1="30" x2="%s" y2="70" data-value="8" style="stroke:var(--muted)"/>\n</svg>'
        one = self.BARS.replace(' data-value="8"', "")
        self.draw(one.replace("</svg>", line % (136, 136)))
        self.assertNotIn("value-", self.check()[1])
        self.draw(one.replace("</svg>", line % (100, 100)))
        self.assertIn("PROBLEM fig-1: value-mismatch", self.check()[1])

    def test_a_shape_of_values_with_no_marked_value_is_a_warning(self):
        self.draw(GOOD, BRIEF.replace("shape: the Gap", "shape: n-of-m fill"))
        code, out = self.check()
        self.assertIn("WARN fig-1: values-not-marked", out)
        self.assertEqual(code, 0, out)


class LimitOnAShare(Folder):
    SHARE = DrawnValues.BARS.replace('data-value="3"', 'data-value="3" data-of="8"').replace(' data-value="8"', "")
    LINE = '<line x1="%s" y1="30" x2="%s" y2="70" data-value="8" style="stroke:var(--muted)"/>\n</svg>'

    def test_a_limit_across_a_share_is_measured_on_the_track(self):
        self.draw(self.SHARE.replace("</svg>", self.LINE % (136, 136)))
        self.assertNotIn("value-", self.check()[1])
        self.draw(self.SHARE.replace("</svg>", self.LINE % (100, 100)))
        self.assertIn("PROBLEM fig-1: value-mismatch", self.check()[1])

    def test_a_line_with_a_value_and_nothing_to_measure_it_on_is_a_warning(self):
        self.draw(GOOD.replace("</svg>", self.LINE % (100, 100)))
        self.assertIn("WARN fig-1: value-no-scale", self.check()[1])

    def test_a_layout_number_on_the_data_line_gets_a_hint(self):
        self.draw(GOOD, BRIEF.replace("data: before 3 of 8", "data: row 1 before 3 of 8"))
        out = self.check()[1]
        self.assertIn("value-not-drawn", out)
        self.assertIn("the top row", out)


FREE = """<svg xmlns="http://www.w3.org/2000/svg" width="400" height="160" viewBox="0 0 400 160" role="img" aria-labelledby="t">
  <title id="t">Checks</title>
  <style>.big, text.b { font-size: 16px; } #box { stroke: #333; }</style>
  <defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#333"/></marker></defs>
  <g font-family="Helvetica, Arial, sans-serif" fill="#1f2328" font-size="14">
    <rect id="box" x="20" y="40" width="130" height="50" rx="6" fill="#0a5bd3"/>
    <text x="34" y="70" fill="#ffffff">3 of 8 pass</text>
    <line x1="152" y1="65" x2="236" y2="65" stroke="#333" marker-end="url(#arrow)"/>
    <rect x="240" y="40" width="130" height="50" rx="6" fill="#e3f4ea"/>
    <text class="big" x="254" y="70">all 8 pass</text>
  </g>
</svg>
"""


class Look(Folder):
    """What the agent that draws sees: one file, its faults, its picture."""

    def look(self, svg):
        path = self.root / "drawing.svg"
        path.write_text(svg)
        return run(F, "look", path)

    def test_a_file_that_does_not_parse_or_has_no_viewbox_is_named(self):
        self.assertIn("not-xml", self.look(FREE.replace("3 of 8", "3 & 8"))[1])
        self.assertIn("no-viewbox", self.look(FREE.replace(' viewBox="0 0 400 160"', ""))[1])

    @unittest.skipUnless(HAS_BROWSER, "needs playwright")
    def test_a_clean_file_has_no_fault_and_gets_its_picture(self):
        code, out = self.look(FREE)
        self.assertEqual(code, 0, out)
        self.assertIn("0 possible faults", self.last(out))
        self.assertTrue((self.root / "drawing.png").stat().st_size > 1000)

    @unittest.skipUnless(HAS_BROWSER, "needs playwright")
    def test_a_colour_name_that_is_defined_nowhere_a_missing_font_and_a_collision_are_faults(self):
        self.assertIn("undefined-colour: --ok-zone", self.look(FREE.replace('fill="#e3f4ea"', 'fill="var(--ok-zone)"'))[1])
        self.assertIn("no-font", self.look(FREE.replace('font-family="Helvetica, Arial, sans-serif" ', ""))[1])
        self.assertIn("text-", self.look(FREE.replace('x="254" y="70"', 'x="40" y="70"'))[1])


class DrawnFreely(Folder):
    """A figure that types its own colours is drawn as its maker likes; the script gives it what a text and a page need."""

    def placed(self, svg=FREE):
        self.draw(svg, None)
        code, out = run(F, "place", self.text)
        self.assertEqual(code, 0, out)
        return (self.figs / "fig-1.svg").read_text()

    def test_its_colours_fonts_ids_and_missing_label_are_no_finding(self):
        self.draw(FREE, None)
        code, out = self.check()
        self.assertEqual(self.last(out), "OK: nothing to fix. Checked: 1 mark, sizes not measured.")
        self.assertEqual(code, 0, out)

    def test_a_colour_it_names_itself_is_its_own(self):
        """`look` calls a variable that the file defines no fault, so `check` does too, and `place` keeps it where the shapes can read it."""
        for on in ("svg", ":root", "g, svg", "#fig-1"):
            svg = self.placed(FREE.replace("<style>", f"<style>{on} {{ --sky: #e3f4ea; }} ").replace('fill="#e3f4ea"', 'fill="var(--sky)"'))
            self.assertRegex(svg, r"#fig-1 \{ ?--sky: #e3f4ea; ?\}", on)
            self.assertIn("data-own", svg)
            self.assertIn("data-ground", svg)
            self.assertNotIn("data-tokens", svg)

    def test_a_colour_name_that_nothing_defines_is_still_a_problem(self):
        self.draw(FREE.replace('fill="#e3f4ea"', 'fill="var(--sky)"').replace("<style>", "<style>svg { --sea: #e3f4ea; } "), None)
        code, out = self.check()
        self.assertIn("--sky is no token", out)
        self.assertEqual(code, 1, out)

    def test_place_gives_it_the_sentence_the_id_the_size_and_a_light_ground(self):
        svg = self.placed()
        root = svg[:svg.index(">")]
        self.assertIn('id="fig-1"', root)
        self.assertIn(f'aria-label="{CLAIM}"', root)
        self.assertIn('width="400" height="160"', root)
        self.assertNotIn("aria-labelledby", root)
        self.assertNotIn("<title", svg)
        self.assertRegex(svg, r'<rect data-ground="" x="0" y="0" width="400" height="160"[^>]*fill="#ffffff"')
        self.assertNotIn("data-tokens", svg)
        self.assertIn(f"![{CLAIM}](figures/text/fig-1.svg)", self.text.read_text())

    PAINTED = FREE.replace("<style>", "<style>rect { fill: #0a5bd3; fill-opacity: 0.4; stroke: #333; opacity: 0.5; } ")

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_its_own_rule_for_rects_does_not_paint_the_light_ground(self):
        from playwright.sync_api import sync_playwright
        self.placed(self.PAINTED)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto((self.figs / "fig-1.svg").as_uri())
            got = page.evaluate("[...document.querySelectorAll('rect')].map(r => getComputedStyle(r)).map(c => [c.fill, c.fillOpacity, c.stroke, c.opacity])")
            browser.close()
        self.assertEqual(got[0], ["rgb(255, 255, 255)", "1", "none", "1"])
        self.assertEqual(got[1], ["rgb(10, 91, 211)", "0.4", "rgb(51, 51, 51)", "0.5"], "the figure's own rects keep its rule")

    def test_a_light_ground_placed_before_is_mended_and_one_its_maker_changed_is_not(self):
        once = self.placed(self.PAINTED)
        before = re.sub(r"<rect data-ground=[^>]*>", '<rect data-ground="" x="0" y="0" width="400" height="160" rx="8" fill="#ffffff"/>', once)
        self.assertNotEqual(before, once)
        self.assertEqual(self.placed(before), once)
        cream = re.sub(r'<rect data-ground=[^>]*>', '<rect data-ground="" x="0" y="0" width="400" height="160" fill="#fffbeb"/>', once)
        self.assertEqual(self.placed(cream), cream)

    def test_place_keeps_its_names_apart_from_another_figure(self):
        svg = self.placed()
        for piece in ('id="fig-1-arrow"', "url(#fig-1-arrow)", 'id="fig-1-box"', "#fig-1 .big, #fig-1 text.b {", "#fig-1 #fig-1-box {"):
            self.assertIn(piece, svg)
        self.assertNotIn("url(#arrow)", svg)

    def test_a_renumbered_figure_keeps_its_style_rules(self):
        """A mark added above it: its file gets the next number, and place runs again."""
        self.placed()
        self.text.write_text(self.text.read_text().replace("# Title\n", "# Title\n\nFigure: The checks run after each push.\n"))
        first, second = self.figs / "fig-1.svg", self.figs / "fig-2.svg"
        first.rename(second)
        self.draw(FREE, None)
        for _ in range(2):                                     # the second time changes nothing more
            code, out = run(F, "place", self.text)
            self.assertEqual(code, 0, out)
            svg = second.read_text()
            self.assertIn("<style>#fig-2 .big, #fig-2 text.b { font-size: 16px; } #fig-2 #fig-2-fig-1-box { stroke: #333; }</style>", svg)
        # one that lost its rules to an earlier version of this script gets them back
        second.write_text(svg.replace("#fig-2 .big, #fig-2 text.b {", "#fig-2 #fig-1 .big, #fig-2 #fig-1 text.b {"))
        self.assertEqual(run(F, "place", self.text)[0], 0)
        self.assertEqual(second.read_text(), svg)

    def test_a_rule_for_the_root_still_names_the_root(self):
        style = "<style>svg { color: #333; } /* type, sizes */ svg .big, :root > g { font-size: 16px; } #chart text { font-weight: 600; } svgx { x: 1; }</style>"
        drawn = re.sub(r"<style>.*?</style>", style, FREE).replace("<svg ", '<svg id="chart" ', 1)
        svg = self.placed(drawn)
        self.assertIn("<style>#fig-1 { color: #333; } /* type, sizes */ #fig-1 .big, #fig-1 > g { font-size: 16px; } "
                      "#fig-1 text { font-weight: 600; } #fig-1 svgx { x: 1; }</style>", svg)
        self.assertEqual(self.placed(svg), svg)
        self.assertIn("<style>#fig-1 svg { color: #333; }", self.placed(drawn.replace("<defs>", '<svg x="5"/><defs>')))   # may mean the inner one

    def test_place_twice_changes_nothing_more(self):
        once = self.placed()
        self.assertEqual(run(F, "place", self.text)[0], 0)
        self.assertEqual((self.figs / "fig-1.svg").read_text(), once)

    def test_a_quote_or_an_ampersand_in_the_sentence_stays_valid(self):
        claim = 'With "a" & <b> set, 3 of 8 checks pass.'
        self.text.write_text(f"# Title\n\nThe other 8.\n\nFigure: {claim}\n")
        import xml.etree.ElementTree as ET
        self.assertEqual(ET.fromstring(self.placed()).get("aria-label"), claim)

    def test_an_ampersand_in_the_drawings_own_title_ends_nothing(self):
        """`place` writes the sentence in the title's place, so what the maker's title holds is no fault of the figure."""
        svg = FREE.replace(">Checks<", ">Checks & <b>balances<")
        self.draw(svg, None)
        code, out = self.check()
        self.assertEqual((code, self.last(out)), (0, "OK: nothing to fix. Checked: 1 mark, sizes not measured."), out)
        self.assertNotIn("balances", self.placed(svg))

    def test_a_number_the_text_lacks_is_a_warning(self):
        self.draw(FREE.replace("3 of 8 pass", "3 of 8 pass in 42 ms"), None)
        code, out = self.check()
        self.assertIn("WARN fig-1: new-numbers", out)
        self.assertIn("42", out)
        self.assertEqual(code, 0, out)

    def test_an_example_value_says_that_it_is_one(self):
        svg = FREE.replace('<text class="big"', '<text data-from="example"').replace("all 8 pass", "42 pass")
        self.draw(svg, None)
        self.assertIn("PROBLEM fig-1: unnamed-example", self.check()[1])
        self.draw(svg.replace("3 of 8 pass", "for example"), None)
        self.assertNotIn("example", self.check()[1])

    def test_more_words_than_a_reader_takes_in_are_a_warning(self):
        self.draw(FREE.replace("3 of 8 pass", " ".join(["pass"] * 91)), None)
        self.assertIn("WARN fig-1: too-full", self.check()[1])
        self.draw(FREE.replace("3 of 8 pass", " ".join(["pass"] * 80)), None)
        self.assertNotIn("too-full", self.check()[1])

    def test_a_number_worked_out_from_the_text_says_how(self):
        self.draw(FREE.replace('<text class="big"', '<text data-from="8 minus 3"').replace("all 8 pass", "5 more pass"), None)
        code, out = self.check()
        self.assertNotIn("new-numbers", out)
        self.assertIn("NOTE fig-1: worked-out", out)
        self.assertEqual(code, 0, out)

    def test_the_numbers_of_steps_and_of_an_axis_are_no_facts(self):
        steps = '<text x="5" y="140">\u2461 waits</text><text x="5" y="20">2. Then</text><text x="150" y="20">2nd run</text>'
        axis = "".join(f'<text x="390" y="{150 - i * 30}">{i * 15}</text>' for i in range(5))
        self.draw(FREE.replace("</g>", steps + axis + "</g>"), None)
        self.assertNotIn("new-numbers", self.check()[1])
        self.draw(FREE.replace("</g>", steps + axis.replace(">45<", ">47<") + "</g>"), None)
        self.assertIn("47", self.check()[1])

    def test_a_small_number_that_stands_alone_is_a_fact(self):
        """The text says 8 and the bar says 9. Steps that count up from 1, a 0 and a number the text spells out go unsaid."""
        for more, labels, missed in (("", "9", "9"), ("", "1 2 4", "4"), ("", "1 2 3 4", ""), ("", "0", ""), ("It stopped nine calls.", "9", "")):
            self.text.write_text(TEXT + more + "\n")
            row = "".join(f'<text x="{30 + 50 * i}" y="{110 + 9 * i * i}">{n}</text>' for i, n in enumerate(labels.split()))
            self.draw(FREE.replace("</g>", row + "</g>"), None)
            code, out = self.check()
            self.assertEqual(re.findall(r"WARN fig-1: new-numbers the text does not have: ([\d, ]+)", out), [missed] if missed else [], (more, labels, out))
            self.assertEqual(code, 0, out)

    def test_a_script_and_a_link_out_are_problems_here_too(self):
        self.draw(FREE.replace("</svg>", '<script>1</script><image href="https://a.example/x.png"/></svg>'), None)
        out = self.check()[1]
        self.assertIn("PROBLEM fig-1: banned-element", out)
        self.assertIn("PROBLEM fig-1: external-ref", out)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_measured_it_passes_and_its_overlaps_are_found(self):
        self.draw(FREE, None)
        code, out = run(F, "check", self.text)
        self.assertNotIn("WARN", out)
        self.assertEqual(code, 0, out)
        self.draw(FREE.replace('x="254" y="70"', 'x="40" y="72"'), None)
        code, out = run(F, "check", self.text)
        self.assertIn("PROBLEM fig-1: text-collision", out)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_two_lines_set_close_are_advice_and_an_arrow_into_a_group_is_a_warning(self):
        close = FREE.replace('all 8 pass</text>', 'all 8 pass</text><text x="257" y="88">checks</text>')
        self.draw(close.replace('x2="236" y2="65"', 'x2="290" y2="65"'), None)
        code, out = run(F, "check", self.text)
        self.assertIn("NOTE fig-1: text-collision", out)
        self.assertIn("WARN fig-1: edge-through-node", out)
        self.assertEqual(code, 0, out)

    @unittest.skipUnless(HAS_BROWSER, "the playwright package is not installed")
    def test_a_dark_page_and_a_dark_deck_leave_its_colours_alone(self):
        from playwright.sync_api import sync_playwright
        self.placed()
        page_file = self.root / "page.html"
        code, out = run("render-page/scripts/render.py", self.text, "-o", page_file)
        self.assertEqual(code, 0, out)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(color_scheme="dark")
            page.goto(page_file.as_uri())
            got = page.evaluate("[...document.querySelectorAll('.fig text')].map(t => [getComputedStyle(t).fill, getComputedStyle(t).fontFamily])")
            frame = page.evaluate("getComputedStyle(document.querySelector('.fig')).backgroundColor")
            browser.close()
        self.assertEqual([g[0] for g in got], ["rgb(255, 255, 255)", "rgb(31, 35, 40)"])
        self.assertEqual(frame, "rgb(255, 255, 255)", "the frame around a white card is white too")
        self.assertIn("Helvetica", got[0][1])
        deck = (SKILLS / "render-presentation/assets/deck.html").read_text()
        self.assertIn(".fig > svg:not([data-own]) text", deck)
