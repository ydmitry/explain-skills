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
        self.assertEqual(out.strip().split("\n")[-1], "OK: nothing to fix. Checked: 2 slides (1 key), against the text.")
        self.assertNotRegex(out, r"\b[a-z_]+=\w")

    def test_without_the_text_the_origin_is_not_checked_and_it_says_so(self):
        code, out = self.check(SLIDES.replace("3 of 8", "5 of 9"), text=False)
        self.assertEqual(code, 0, out)
        self.assertTrue(out.strip().endswith("Checked: 2 slides (1 key), with no text to compare."), out)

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

    def test_a_takeaway_and_notes_are_read_to_their_last_line(self):
        nine = " ".join(["The guard now runs first."] * 2) + "\n"
        code, out = self.check(SLIDES.replace("Takeaway: A bad header never registers.\n", "Takeaway: " + nine * 3 + "Notes: " + nine * 5 + "1. " + nine))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 long-takeaway 30 words", out)
        self.assertNotIn("long-slide", out)                             # neither the takeaway nor the notes are in the body
        self.assertIn("FIX: 1 problem.", out)                           # and the number of a list in the notes is no number of the slide

    def test_a_year_that_a_line_break_puts_first_is_a_number_of_the_takeaway(self):
        code, out = self.check(SLIDES.replace("Takeaway: A bad header never registers.", "Takeaway: A bad header never registers after\n2026. All pass."))
        self.assertIn("PROBLEM slide 2 number-not-in-text 2026", out)

    def test_a_list_and_a_table_right_under_a_takeaway_are_in_the_body(self):
        for line in ("- " + "The guard now runs first. " * 9 + "\n", "| " + "The guard now runs first. " * 9 + "|\n|---|\n"):
            code, out = self.check(SLIDES + line)
            self.assertIn("PROBLEM slide 2 long-slide 50 words", out)
            self.assertNotIn("long-takeaway", out)

    def test_a_line_that_starts_with_key_and_marks_nothing_is_compared_with_the_text(self):
        code, out = self.check(SLIDES.replace("A bad header never registers.\n\nTakeaway", "Key: P is passed\n\nTakeaway"))
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide 2 word-not-in-text key", out)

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
        self.assertIn("OK: nothing to fix, 1 warning. Checked:", out)

    def test_more_than_five_key_slides_is_a_warning(self):
        one = "\n## The guard now runs first\n\nA bad header never registers.\n\nTakeaway: A bad header never registers.\nKey: yes\n"
        code, out = self.check(SLIDES + one * 5)
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 7 slides (6 key)", out)
        self.assertIn("WARN many-key-slides 6", out)

    def test_a_file_with_no_title_or_no_slide_is_a_problem(self):
        code, out = self.check("Some words.\n")
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM no-title", out)
        self.assertIn("PROBLEM no-slides", out)
        self.assertIn("FIX: 2 problems. Checked: 0 slides", out)

    def test_a_heading_inside_a_code_fence_is_no_slide(self):
        fenced = SLIDES.replace("A bad header never registers.\n\nTakeaway", "```\n## header\n```\n\nTakeaway")
        code, out = self.check(fenced)
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 2 slides", out)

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


def deck(*slides):
    """A file of slides from (title, line of the body, extra lines) for each slide."""
    out = "# The guard and the checks\n"
    for title, body, *more in slides:
        out += f"\n## {title}\n\n{body}\n\nTakeaway: One run showed it.\n" + "".join(m + "\n" for m in more)
    return out


class TheTieBetweenKeySlides(unittest.TestCase):
    """The title of a key slide takes up a thing the key slide before it showed. No text here: no origin check."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, slides):
        (self.dir / "slides.md").write_text(slides)
        return run(C, "slides.md", cwd=self.dir)

    def test_a_key_slide_that_takes_up_nothing_from_the_key_slide_before_is_a_warning(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass.", "Key: yes"),
                                    ("A bad header never registers", "It is refused.", "Key: yes")))
        self.assertEqual(code, 0, out)
        self.assertIn("WARN slide 2 key-no-link", out)
        self.assertIn("key slide 1", out)
        self.assertIn("1 warning.", out)

    def test_a_key_slide_that_takes_up_a_word_of_the_key_slide_before_is_clean(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass.", "Key: yes"),
                                    ("The guard now runs first", "It reads the header.", "Key: yes")))
        self.assertNotIn("warning", out.splitlines()[-1])

    def test_slides_that_are_not_key_get_no_such_warning(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass."),
                                    ("A bad header never registers", "It is refused.")))
        self.assertNotIn("warning", out.splitlines()[-1])

    def test_the_key_slides_are_a_series_of_their_own(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass.", "Key: yes"),
                                    ("The guard reads the header first", "It is short."),
                                    ("A bad header never registers", "It is refused.", "Key: yes")))
        self.assertEqual(code, 0, out)
        self.assertIn("WARN slide 3 key-no-link", out)
        self.assertIn("key slide 1", out)
        self.assertIn("1 warning.", out)

    def test_the_word_may_stand_in_the_body_of_the_key_slide_before(self):
        code, out = self.check(deck(("The guard made every check pass", "A bad header is refused.", "Key: yes"),
                                    ("A header is read before the file", "It is short.", "Key: yes")))
        self.assertNotIn("key-no-link", out)

    def test_a_longer_form_of_a_word_still_ties(self):
        code, out = self.check(deck(("An interrupted node runs again", "It runs twice.", "Key: yes"),
                                    ("An answer to the interrupt comes back", "It is a value.", "Key: yes")))
        self.assertNotIn("key-no-link", out)

    def test_a_small_word_ties_nothing(self):
        code, out = self.check(deck(("Not every check passed after the first run", "Three failed.", "Key: yes"),
                                    ("Not every header is read first", "Some are skipped.", "Key: yes")))
        self.assertIn("WARN slide 2 key-no-link", out)

    def test_the_speaker_notes_tie_nothing(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass.", "Key: yes", "Notes: The header is read first."),
                                    ("A bad header never registers", "It is refused.", "Key: yes")))
        self.assertIn("WARN slide 2 key-no-link", out)

    def test_a_word_that_most_slides_hold_ties_nothing(self):
        slides = [("The guard made every check pass", "After it all 8 pass.", "Key: yes"),
                  ("The guard reads the header first", "It is short."),
                  ("The guard refuses a bad header", "It never registers."),
                  ("The guard keeps a log", "One line for each file."),
                  ("The guard is slow on a large file", "It reads every byte.", "Key: yes")]
        code, out = self.check(deck(*slides))
        self.assertIn("WARN slide 5 key-no-link", out)                  # "guard" is on all five slides
        slides[4] = ("The guard is slow on a large file, though every check passes", "It reads every byte.", "Key: yes")
        code, out = self.check(deck(*slides))
        self.assertNotIn("key-no-link", out)                            # "check" and "pass" are on the first slide alone

    def test_in_a_deck_of_under_five_slides_every_word_counts(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass.", "Key: yes"),
                                    ("The guard reads the header first", "It is short."),
                                    ("The guard is slow on a large file", "It reads every byte.", "Key: yes")))
        self.assertNotIn("key-no-link", out)

    def test_a_title_that_opens_with_a_pointing_word_is_a_warning(self):
        for first in ("It", "This", "Also,", "But"):
            code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass."),
                                        (f"{first} the guard runs first", "It reads the header.")))
            self.assertEqual(code, 0, out)
            self.assertIn("WARN slide 2 pointer-title", out, first)

    def test_a_pointing_word_inside_a_title_is_no_warning(self):
        code, out = self.check(deck(("The guard made every check pass", "After it all 8 pass."),
                                    ("The guard runs first, and it reads the header", "It is short.")))
        self.assertNotIn("pointer-title", out)


if __name__ == "__main__":
    unittest.main()
