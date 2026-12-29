import os
import tempfile
import unittest
from pathlib import Path

from util import run

E = "explain-well/scripts/explain_check.py"
GOOD = "# Retry policy\n\nA failed charge is retried 5 times. **The limit is 5.**\n"
LONG = "# Retry policy\n\n" + " ".join(["word"] * 70) + ".\n"


class OneCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.text = self.root / "text.md"

    def tearDown(self):
        self.tmp.cleanup()

    def last(self, out):
        return out.strip().split("\n")[-1]

    def test_a_clean_text_passes_with_one_line_for_each_check_that_ran(self):
        self.text.write_text(GOOD)
        code, out = run(E, self.text)
        self.assertEqual(code, 0)
        self.assertIn("form: nothing to fix", out)
        self.assertTrue(self.last(out).startswith("OK: nothing to fix. Checked: form"), out)

    def test_one_line_counts_the_links_quotes_screenshots_and_figures_of_the_text(self):
        self.text.write_text("# Retry policy\n\nA failed charge is retried 5 times ([retry.py](src/retry.py)). **The limit is 5.**\n\n"
                             "> the limit of five retries is set here\n\n![the dashboard on 3 May](shots/dash.png)\n\n"
                             "Figure: Before the guard 60% of the runs were covered, after it 95%.\n")
        _, out = run(E, self.text)
        self.assertIn("In the text: 1 link, 1 quote, 1 screenshot, 1 figure.", out)

    def test_a_problem_of_the_form_check_is_shown_and_fails_the_whole(self):
        self.text.write_text(LONG)
        code, out = run(E, self.text)
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM", out)
        self.assertIn("paragraph of 70 words", out)
        self.assertTrue(self.last(out).startswith("FIX: form"), out)

    def test_the_sentence_pass_is_compared_with_its_copy_when_there_is_one(self):
        self.text.write_text(GOOD)
        run("deslop-prose/scripts/prose_check.py", "start", self.text)
        self.text.write_text(GOOD.replace("5 times", "7 times"))
        code, out = run(E, self.text)
        self.assertEqual(code, 1)
        self.assertIn("sentences", self.last(out))

    def test_with_no_copy_the_sentence_check_is_left_out_and_said_so(self):
        self.text.write_text(GOOD)
        code, out = run(E, self.text)
        self.assertIn("sentences: not checked, no copy from before the sentence pass", out)

    def test_words_of_the_text_do_not_pass_for_a_missing_copy(self):
        before = "# Retry policy\n\n## Restart when the header is missing\n\n**A failed charge is retried 5 times.** Each try waits 600 seconds.\n"
        self.text.write_text(before)
        run("deslop-prose/scripts/prose_check.py", "start", self.text)
        for after in (before.replace("## Restart when", "## When").replace("5 times", "some times").replace("600 seconds", "a while"),
                      before.replace("# Retry policy", "# No copy from before the start is missing, not found")):
            self.text.write_text(after)
            code, out = run(E, self.text)
            self.assertEqual(code, 1, out)
            self.assertIn("sentences: something to fix, listed above", out)
            self.assertIn("ERROR heading changed or removed", out)

    def test_after_a_read_the_sentence_check_is_left_out(self):
        self.text.write_text(GOOD)
        run("deslop-prose/scripts/prose_check.py", "start", self.text)
        self.text.write_text(GOOD.replace("5 times", "7 times"))
        code, out = run(E, self.text, "--after-read")
        self.assertEqual(code, 0)
        self.assertIn("sentences: not checked after a read", out)

    def test_after_a_read_a_page_made_before_the_fix_is_a_warning(self):
        self.text.write_text(GOOD.replace("5 times", "7 times"))
        run("render-page/scripts/render.py", self.text)
        page = self.root / "text.html"
        os.utime(page, (page.stat().st_mtime - 60,) * 2)
        self.text.write_text(GOOD)
        code, out = run(E, self.text, "--after-read")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN older-than-the-text text.html", out)
        self.assertTrue(self.last(out).startswith("OK: nothing to fix, 1 warning."), out)
        self.assertNotIn("older-than-the-text", run(E, self.text)[1])
        run("render-page/scripts/render.py", self.text)
        self.assertNotIn("WARN", run(E, self.text, "--after-read")[1])

    def test_after_a_read_slides_made_before_the_fix_are_a_warning(self):
        slides = self.root / "slides.html"
        slides.write_text("made from slides.md")
        os.utime(slides, (slides.stat().st_mtime - 60,) * 2)
        self.text.write_text(GOOD)
        self.assertIn("WARN older-than-the-text slides.html", run(E, self.text, "--after-read")[1])

    def test_the_sources_folder_is_checked_when_given(self):
        self.text.write_text(GOOD)
        src = self.root / "retry.py"
        src.write_text("MAX_RETRIES = 5\n")
        folder = self.root / "sources" / "x"
        run("keep-sources/scripts/sources.py", "add", folder, "--source", src, "--quote", "MAX_RETRIES = 5", "--says", "A failed charge is retried 5 times.")
        code, out = run(E, self.text, "--sources", folder)
        self.assertEqual(code, 0)
        self.assertIn("sources: nothing to fix", out)
        src.write_text("MAX_RETRIES = 7\n")
        code, out = run(E, self.text, "--sources", folder)
        self.assertEqual(code, 1)
        self.assertIn("sources", self.last(out))


    def test_a_fact_with_no_pointer_to_its_source_is_shown_and_fails_nothing(self):
        self.text.write_text(GOOD)
        src = self.root / "retry.py"
        src.write_text("MAX_RETRIES = 5\n")
        folder = self.root / "sources" / "x"
        run("keep-sources/scripts/sources.py", "add", folder, "--source", src, "--quote", "MAX_RETRIES = 5", "--says", "A failed charge is retried 5 times.")
        code, out = run(E, self.text, "--sources", folder)
        self.assertEqual(code, 0)
        self.assertIn("WARN no-pointer", out)
        self.assertIn("pointers: 1 fact with no pointer to its source, listed above", out)
        self.assertIn("1 warning", self.last(out))
        self.text.write_text(GOOD.replace("5 times.", "5 times (`retry.py:1`)."))
        code, out = run(E, self.text, "--sources", folder)
        self.assertIn("pointers: every stated fact points at its source", out)
        self.assertNotIn("warning", self.last(out))

    def test_a_long_text_with_no_figure_is_a_warning_that_fails_nothing(self):
        self.text.write_text(LONG_TEXT)
        code, out = run(E, self.text)
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"WARN no-figure: \d+ sections and no `Figure:` line")
        self.assertRegex(out, r"sections: \d+ warnings, listed above")
        self.assertRegex(self.last(out), r"^OK: nothing to fix, \d+ warnings")

    def test_a_long_text_with_a_figure_line_has_no_figure_warning(self):
        self.text.write_text(LONG_TEXT.replace("## Part 2", "Figure: Part 1 comes before part 2.\n\n## Part 2"))
        code, out = run(E, self.text)
        self.assertNotIn("WARN no-figure", out)
        self.assertRegex(out, r"Part 1\s+\d+\s+0\s+0\s+1\s+0")

    def test_a_short_text_needs_no_figure(self):
        self.text.write_text(GOOD)
        code, out = run(E, self.text)
        self.assertNotIn("WARN no-figure", out)
        self.assertNotIn("warning", self.last(out))

    def test_a_section_with_a_number_and_no_source_is_shown_and_fails_nothing(self):
        self.text.write_text("# Report\n\n## Nobody was paged\n\n**The alert was off for 7 days.** " + " ".join(["word"] * 45) + ".\n")
        code, out = run(E, self.text)
        self.assertEqual(code, 0, out)
        self.assertIn('WARN no-link section "Nobody was paged"', out)
        self.assertIn('WARN no-quote section "Nobody was paged"', out)
        self.assertIn("sections: 2 warnings, listed above", out)

    def test_words_in_code_do_not_make_a_text_long(self):
        self.text.write_text(GOOD + "\n```\n" + "x = 1\n" * 600 + "```\n")
        code, out = run(E, self.text)
        self.assertNotIn("WARN no-figure", out)


PARAGRAPH = "**The point of this part.** " + " ".join(f"fact{i}" for i in range(38)) + ".\n\n"
LONG_TEXT = "# Report\n\n" + "".join(f"## Part {k}\n\n" + PARAGRAPH * 4 for k in range(1, 5))


if __name__ == "__main__":
    unittest.main()
