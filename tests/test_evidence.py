import tempfile
import unittest
from pathlib import Path

from util import run

V = "explain-well/scripts/evidence.py"
WORDS = " ".join(["the", "guard", "runs", "first", "so", "a", "bad", "header", "never", "registers"] * 5) + "."
BACKED = f"""## The retry limit is five

**A failed charge is retried 5 times.** The setting says "MAX_RETRIES = 5 in the config" ([retry.py](src/retry.py#L12)). {WORDS}

Figure: Five retries, then the charge fails.
"""
BARE = f"""## Nobody was paged

**The alert was off for 7 days.** {WORDS}
"""


class PerSection(unittest.TestCase):
    """Each section holds one idea, so each one is counted on its own: what points at a source, what quotes it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.text = Path(self.tmp.name) / "text.md"

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, body: str):
        self.text.write_text(body)
        return run(V, self.text)

    def last(self, out):
        return out.strip().split("\n")[-1]

    def row(self, out, heading):
        return next(l for l in out.splitlines() if l.startswith(heading)).split()[-5:]

    def test_a_table_with_a_row_for_each_section(self):
        code, out = self.check(f"# Report\n\nThe point first.\n\n{BACKED}\n{BARE}")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"Section\s+Words\s+Links\s+Quotes\s+Figures\s+Pictures")
        self.assertEqual(self.row(out, "The retry limit is five")[1:], ["1", "1", "1", "0"])
        self.assertEqual(self.row(out, "Nobody was paged")[1:], ["0", "0", "0", "0"])

    def test_a_section_with_no_link_and_no_quote_is_warned_and_fails_nothing(self):
        code, out = self.check(f"# Report\n\n{BACKED}\n{BARE}")
        self.assertEqual(code, 0, out)
        self.assertIn('WARN no-link section "Nobody was paged"', out)
        self.assertIn('WARN no-quote section "Nobody was paged"', out)
        self.assertNotIn('section "The retry limit is five"', out)
        self.assertRegex(self.last(out), r"^OK: nothing to fix, 2 warnings\. Checked: 2 sections")

    def test_the_opening_and_a_short_section_are_not_warned(self):
        code, out = self.check(f"# Report\n\n**The point.** {WORDS}\n\n## Open\n\nWho pays is open.\n\n{BACKED}")
        self.assertNotIn("WARN", out)

    def test_a_first_section_that_is_only_a_list_is_the_summary_and_not_warned(self):
        summary = "## Summary\n\n" + "".join(f"- Point {k}: 4 of 8 checks passed, {WORDS}\n" for k in range(3))
        code, out = self.check(f"# Report\n\nStatus on 3 May.\n\n{summary}\n{BARE}")
        self.assertNotIn('section "Summary"', out)
        self.assertIn('WARN no-link section "Nobody was paged"', out)

    def test_a_list_further_down_is_warned(self):
        listed = "## Steps\n\n" + "".join(f"- Step {k}: wait 5 minutes, {WORDS}\n" for k in range(3))
        code, out = self.check(f"# Report\n\n{BACKED}\n{listed}")
        self.assertIn('WARN no-link section "Steps"', out)

    def test_a_section_with_no_number_and_no_link_is_not_warned(self):
        code, out = self.check(f"# Report\n\n## What is still open\n\nWho decides is not known. {WORDS}\n")
        self.assertNotIn("WARN", out)

    def test_a_section_with_a_link_and_no_number_still_needs_a_quote(self):
        code, out = self.check(f"# Report\n\n## The guard\n\nAs [the guide](g.md) says, {WORDS}\n")
        self.assertIn('WARN no-quote section "The guard"', out)
        self.assertNotIn("WARN no-link", out)

    def test_a_path_with_a_line_is_a_link_and_a_bare_file_name_is_not(self):
        code, out = self.check(f"# R\n\n## A\n\nSee `src/retry.py:12`. {WORDS}\n\n## B\n\nSee `run.log`. {WORDS}\n")
        self.assertEqual(self.row(out, "A")[1], "1")
        self.assertEqual(self.row(out, "B")[1], "0")

    def test_a_path_with_a_range_or_a_list_of_lines_is_one_link(self):
        for path in ("`src/retry.py:12-14`", "`src/retry.py:12–14`", "`src/retry.py:12, 40`", "`src/retry.py:12-14,40-44`", "`src/retry.py#L12-L14`",
                     "[`src/retry.py:12-14`](src/retry.py#L12-L14)"):
            code, out = self.check(f"# R\n\n## A\n\nTried 5 times ({path}). {WORDS}\n")
            self.assertEqual(self.row(out, "A")[1], "1", path)
            self.assertNotIn("WARN no-link", out)
        code, out = self.check(f"# R\n\n## A\n\nTried 5 times (`retry.py:3 tries`, `retry.py:`). {WORDS}\n")
        self.assertEqual(self.row(out, "A")[1], "0")

    def test_a_link_in_a_code_block_is_not_counted(self):
        code, out = self.check(f"# R\n\n## A\n\n{WORDS}\n\n```\n[x](y.md) \"four words in quotes\"\n```\n")
        self.assertEqual(self.row(out, "A")[1:3], ["0", "0"])

    def test_a_quoted_block_counts_and_three_quoted_words_do_not(self):
        code, out = self.check(f"# R\n\n## A\n\n> The guard runs before the parser.\n\n{WORDS}\n\n## B\n\nIt said \"runs before parser\". {WORDS}\n")
        self.assertEqual(self.row(out, "A")[2], "1")
        self.assertEqual(self.row(out, "B")[2], "0")

    def test_words_in_curly_marks_are_a_quote_like_those_in_straight_ones(self):
        code, out = self.check(f"# R\n\n## A\n\nIt says “the tenant’s notice is \"thirty days\" long” and “runs before parser”. {WORDS}\n")
        self.assertEqual(self.row(out, "A")[2], "1")

    def test_a_screenshot_is_a_picture_and_a_placed_figure_is_not(self):
        body = (f"# R\n\n## A\n\n{WORDS}\n\n![The error dialog at 14:05](shots/error.png)\n\n"
                "![Five retries](figures/text/fig-1.svg)\n\nFigure: Five retries, then the charge fails.\n")
        code, out = self.check(body)
        self.assertEqual(self.row(out, "A")[3:], ["1", "1"])

    def test_a_path_with_brackets_or_a_space_is_read_whole(self):
        body = (f"# R\n\n## A\n\n{WORDS}\n\n![The error dialog at 14:05](<shots (2)/error.png>)\n\n"
                "![Five retries](<figures/text (2)/fig-1.svg>)\n\nFigure: Five retries, then the charge fails.\n")
        row = self.row(self.check(body)[1], "A")
        self.assertEqual(row[3:], ["1", "1"])
        self.assertEqual(row[0], self.row(self.check(body.replace(" (2)", ""))[1], "A")[0])

    def test_a_long_text_with_no_figure_is_warned(self):
        code, out = self.check("# R\n\n" + "".join(f"## Part {k}\n\n{WORDS}\n\n" for k in range(12)))
        self.assertRegex(out, r"WARN no-figure: \d+ sections and no `Figure:` line")
        code, out = self.check("# R\n\nFigure: One part leads to the next.\n\n" + "".join(f"## Part {k}\n\n{WORDS}\n\n" for k in range(12)))
        self.assertNotIn("WARN no-figure", out)

    def test_two_sections_with_no_figure_are_warned_however_short(self):
        code, out = self.check(f"# R\n\n{BARE}\n## Next\n\nAsk the team.\n")
        self.assertRegex(out, r"WARN no-figure: 2 sections and no `Figure:` line")

    def test_a_text_with_one_section_or_none_needs_no_figure(self):
        code, out = self.check("# R\n\n" + "Short. " * 600 + "\n\n" + BARE)
        self.assertNotIn("WARN no-figure", out)

    def test_a_subsection_belongs_to_its_section(self):
        code, out = self.check(f"# R\n\n## A\n\n{WORDS}\n\n### A detail\n\nSee [the file](a.md).\n")
        self.assertEqual(self.row(out, "A")[1], "1")
        self.assertNotIn("A detail", out)


if __name__ == "__main__":
    unittest.main()
