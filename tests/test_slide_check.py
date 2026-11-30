import tempfile
import unittest
from pathlib import Path

from util import run

C = "slide-writing/scripts/slide_check.py"
TEXT = """# The guard and the checks

**The guard made every check pass.** Before the guard 3 of 8 checks passed, after it all 8 pass.

## What changed

The guard now runs first, so a bad header never registers. One run on one machine showed it.
"""
SLIDES = """# The guard and the checks

## The guard made every check pass

- Before the guard 3 of 8 checks passed
- After it all 8 pass

Takeaway: The guard made every check pass.
Key: yes
Notes: One run on one machine showed it.

## The guard now runs first

A bad header never registers.

Takeaway: A bad header never registers.
"""


class SlideCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "text.md").write_text(TEXT)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, slides, *args, text=True):
        (self.dir / "slides.md").write_text(slides)
        return run(C, "slides.md", *(["text.md"] if text else []), *args, cwd=self.dir)

    def test_clean_slides_pass(self):
        code, out = self.check(SLIDES)
        self.assertEqual(code, 0, out)
        self.assertIn("slides=2 key=1", out)
        self.assertIn("source=yes", out)
        self.assertTrue(out.strip().endswith("problems=0"), out)

    def test_without_the_text_the_origin_is_not_checked_and_it_says_so(self):
        code, out = self.check(SLIDES.replace("3 of 8", "5 of 9"), text=False)
        self.assertEqual(code, 0, out)
        self.assertIn("source=no", out)

    def test_a_slide_with_no_takeaway_is_a_problem(self):
        code, out = self.check(SLIDES.replace("Takeaway: A bad header never registers.\n", ""))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 no-takeaway", out)

    def test_a_number_the_text_lacks_is_a_problem(self):
        code, out = self.check(SLIDES.replace("3 of 8", "5 of 8"))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 1 number-not-in-text 5", out)

    def test_a_word_the_text_lacks_is_a_problem(self):
        code, out = self.check(SLIDES.replace("A bad header never registers.\n\nTakeaway", "A broken header never registers.\n\nTakeaway"))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 word-not-in-text broken", out)

    def test_a_plural_of_a_word_of_the_text_is_no_new_word(self):
        code, out = self.check(SLIDES.replace("A bad header never registers.\n\nTakeaway", "Bad headers never register.\n\nTakeaway"))
        self.assertEqual(code, 0, out)

    def test_small_words_that_carry_no_fact_are_not_looked_up(self):
        code, out = self.check(SLIDES.replace("A bad header never registers.\n\nTakeaway", "They are bad headers, and they never register.\n\nTakeaway"))
        self.assertEqual(code, 0, out)

    def test_a_negation_the_text_lacks_is_still_a_problem(self):
        code, out = self.check(SLIDES.replace("- After it all 8 pass", "- After it not all 8 pass"))
        self.assertEqual(code, 1)
        self.assertIn("word-not-in-text not", out)

    def test_the_speaker_notes_are_checked_against_the_text_too(self):
        code, out = self.check(SLIDES.replace("One run on one machine", "Seven runs on one machine"))
        self.assertEqual(code, 1)
        self.assertIn("word-not-in-text seven", out)

    def test_a_slide_body_over_forty_words_is_a_problem(self):
        long = " ".join(["The guard now runs first."] * 9)
        code, out = self.check(SLIDES.replace("A bad header never registers.\n\nTakeaway", long + "\n\nTakeaway"))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 long-slide 45 words", out)

    def test_two_figures_on_one_slide_is_a_problem(self):
        marks = "Figure: The guard made every check pass.\n\nFigure: The guard now runs first.\n\nTakeaway: A bad"
        code, out = self.check(SLIDES.replace("A bad header never registers.\n\nTakeaway: A bad", marks))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 two-figures", out)

    def test_a_long_title_and_a_long_takeaway_are_problems(self):
        title = "## The guard now runs first so a bad header never registers on one machine after it"
        take = "Takeaway: " + " ".join(["a bad header never registers"] * 5) + "."
        code, out = self.check(SLIDES.replace("## The guard now runs first", title).replace("Takeaway: A bad header never registers.", take))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 long-title 16 words", out)
        self.assertIn("PROBLEM slide 2 long-takeaway 25 words", out)

    def test_a_title_of_two_words_is_a_warning_not_a_problem(self):
        code, out = self.check(SLIDES.replace("## The guard now runs first", "## The guard"))
        self.assertEqual(code, 0, out)
        self.assertIn("WARN slide 2 label-title", out)
        self.assertIn("warnings=1", out)

    def test_more_than_five_key_slides_is_a_warning(self):
        one = "\n## The guard now runs first\n\nA bad header never registers.\n\nTakeaway: A bad header never registers.\nKey: yes\n"
        code, out = self.check(SLIDES + one * 5)
        self.assertEqual(code, 0, out)
        self.assertIn("slides=7 key=6", out)
        self.assertIn("WARN many-key-slides 6", out)

    def test_a_file_with_no_title_or_no_slide_is_a_problem(self):
        code, out = self.check("Some words.\n")
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM no-title", out)
        self.assertIn("PROBLEM no-slides", out)

    def test_a_heading_inside_a_code_fence_is_no_slide(self):
        fenced = SLIDES.replace("A bad header never registers.\n\nTakeaway", "```\n## header\n```\n\nTakeaway")
        code, out = self.check(fenced)
        self.assertEqual(code, 0, out)
        self.assertIn("slides=2", out)

    def test_code_in_a_fence_is_not_counted_as_words_of_the_slide(self):
        fenced = SLIDES.replace("A bad header never registers.\n\nTakeaway", "```\n" + "guard --strict\n" * 30 + "```\n\nTakeaway")
        code, out = self.check(fenced, text=False)
        self.assertEqual(code, 0, out)


    def test_a_number_that_ends_a_sentence_is_no_list_marker(self):
        (self.dir / "text.md").write_text(TEXT + "\nIt needs Windows 10, or Windows 11. A public beta is out.\n")
        line = "It needs Windows 10, or Windows 11. A public beta is out."
        (self.dir / "slides.md").write_text(SLIDES.replace("A bad header never registers.\n\nTakeaway", line + "\n\nTakeaway"))
        code, out = run(C, "slides.md", "text.md", cwd=self.dir)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
