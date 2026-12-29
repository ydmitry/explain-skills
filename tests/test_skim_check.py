import tempfile
import unittest
from pathlib import Path

from util import run

K = "skimmable-writing/scripts/skim_check.py"
LONG = " ".join(["word"] * 61)


class SkimCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = Path(self.tmp.name) / "text.md"

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, text: str, *more):
        self.file.write_text(text)
        return run(K, self.file, *more)

    def test_a_text_inside_the_rules_passes(self):
        code, out = self.check("# Title\n\nThe point comes first. **It holds.**\n")
        self.assertEqual(code, 0, out)
        self.assertIn("OK: nothing to fix.", out)

    def test_a_long_paragraph_and_a_section_with_no_bold_are_listed(self):
        code, out = self.check(f"# Title\n\n{LONG}\n")
        self.assertEqual(code, 1)
        self.assertIn("paragraph of 61 words", out)
        self.assertIn("nothing in bold", out)

    def test_a_longer_fence_that_holds_a_shorter_one_ends_at_its_own_close(self):
        prose = "\n\n".join(["**Word.** " + "word " * 50] * 7)
        for block in ("````markdown\n```\nx\n````", "~~~\n```\nx\n~~~"):
            code, out = self.check(f"# Title\n\n{block}\n\n{prose}\n")
            self.assertEqual(code, 1, out)
            self.assertIn("section is 357 words", out)

    def test_code_between_tildes_is_no_part_of_a_section(self):
        code, out = self.check("# Title\n\n**It holds.**\n\n~~~python\n" + "# a b c d\n" * 100 + "~~~\n")
        self.assertEqual(code, 0, out)
        self.assertIn("1 section, 2 words", out)

    def test_the_pipes_of_a_table_are_no_words(self):
        table = "| Setting | Value |\n|---|---|\n" + "| the retry limit | five times a day |\n" * 40
        code, out = self.check(f"# Title\n\n**It holds.**\n\n{table}")
        self.assertEqual(code, 0, out)
        self.assertIn("1 section, 284 words", out)
        code, out = self.check(f"# Title\n\n**It holds.**\n\n{table}" + "| the retry limit | five times a day |\n" * 3)
        self.assertIn("section is 305 words", out)

    def test_a_table_with_one_row_in_bold_is_not_mostly_bold(self):
        table = "| Cut | Before | After | Lift |\n|---|---|---|---|\n" + "| the whole group | 31 | 34 | 3 |\n" * 4
        code, out = self.check(f"# Title\n\n**It holds.** So it stays.\n\n{table}| **phones sold in the last spring** | **32** | **34** | **2** |\n")
        self.assertEqual(code, 0, out)

    def test_a_long_run_of_bullets_is_listed(self):
        code, out = self.check("# Title\n\n**Nine things.**\n\n" + "".join(f"- item {i}\n" for i in range(9)))
        self.assertIn("9 bullets in a row", out)

    def test_a_long_run_of_bullets_is_a_note_and_not_a_problem(self):
        code, out = self.check("# Title\n\n**Nine things.**\n\n" + "".join(f"- item {i}\n" for i in range(9)))
        self.assertEqual(code, 0)
        self.assertIn("NOTE Title: 9 bullets in a row", out)
        self.assertIn("OK: nothing to fix.", out)

    def test_settings_at_the_top_are_not_text(self):
        front = f"---\nname: a-skill\ndescription: {LONG}\n---\n\n"
        code, out = self.check(front + "# Title\n\nThe point comes first. **It holds.**\n")
        self.assertEqual(code, 0, out)

    def test_skim_prints_headings_bold_and_first_sentences(self):
        code, out = self.check("# Title\n\nThe point comes first. More follows here. **It holds.**\n", "--skim")
        self.assertIn("# Title", out)
        self.assertIn("The point comes first.", out)
        self.assertIn("bold: It holds.", out)
        self.assertNotIn("More follows here", out.split("bold:")[0])

    def test_the_last_line_of_a_clean_text_says_ok_and_what_was_checked(self):
        code, out = self.check("# Title\n\nThe point comes first. **It holds.**\n")
        self.assertEqual(out.strip().split("\n")[-1], "OK: nothing to fix. Checked: 1 section, 6 words.")

    def test_the_last_line_of_a_text_outside_the_rules_starts_with_fix_and_says_how_many(self):
        code, out = self.check("# Title\n\n" + "word " * 70 + "\n\n## More\n\nPlain words with nothing in bold.\n")
        self.assertEqual(code, 1, out)
        last = out.strip().split("\n")[-1]
        self.assertRegex(last, r"^FIX: \d+ problems?\. Checked: 2 sections, 76 words\.$")
        self.assertNotRegex(out, r"\b[a-z_]+=\d")

    def test_headings_that_open_with_one_word_are_noted(self):
        code, out = self.check("# Title\n\n## What it reads\n\n## What it prints\n\n## What it cannot show\n\n## Limits\n")
        self.assertIn('NOTE 3 of 5 headings open with "What"', out)

    def test_the_note_on_headings_is_not_a_problem(self):
        code, out = self.check("# Title\n\n## What it reads\n\n## What it prints\n\n## What it cannot show\n\n## Limits\n")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.strip().split("\n")[-1].startswith("OK: nothing to fix."), out)

    def test_headings_that_open_with_different_words_get_no_note(self):
        code, out = self.check("# Title\n\n## Sources\n\n## Reading order\n\n## What it cannot show\n\n## Limits\n")
        self.assertNotIn("NOTE", out)

    def test_two_headings_with_one_opening_word_get_no_note(self):
        code, out = self.check("# Title\n\n## What it reads\n\n## What it prints\n")
        self.assertNotIn("NOTE", out)

    def test_a_shared_word_in_under_two_fifths_of_the_headings_gets_no_note(self):
        heads = ["What it reads", "What it prints", "What it cannot show", "Sources", "Order", "Limits", "Cost", "Records"]
        code, out = self.check("# Title\n\n" + "".join(f"## {h}\n\n" for h in heads))
        self.assertNotIn("NOTE", out)

    def test_a_number_before_the_opening_word_is_left_out(self):
        code, out = self.check("# Title\n\n## 1. How it starts\n\n## 2. How it runs\n\n## 3. how it stops\n")
        self.assertIn('NOTE 3 of 4 headings open with "How"', out)

    def test_a_heading_inside_a_code_fence_is_not_counted(self):
        fence = "```\n# What a\n# What b\n# What c\n```\n"
        code, out = self.check("# Title\n\n## Sources\n\n" + fence + "\n## Limits\n")
        self.assertNotIn("NOTE", out)

    def test_a_long_command_in_a_code_block_is_not_a_long_paragraph(self):
        command = "python3 tool.py " + " ".join(f"--opt{i} v{i}" for i in range(35))
        code, out = self.check(f"# Title\n\n## Install\n\n**Run the block below.** It installs the tool.\n\n```sh\n{command}\n```\n")
        self.assertNotIn("paragraph of", out)
        self.assertEqual(code, 0, out)

    def test_stars_in_code_mark_nothing_in_bold(self):
        prose = "The client passes every option on. " + "word " * 40
        block = "```js\n/** How often a failed charge is asked for again before it is given up. */\nconst MAX = 5;\n/** Waits longer after each try. */\n```\n"
        for code in (block, "It reads `src/**/*.ts` and most of the files that stand next to those, then `lib/**/*.ts`.\n"):
            status, out = self.check(f"# Title\n\n**It passes them on.** {prose}\n\n{code}")
            self.assertEqual(status, 0, out)
            status, out = self.check(f"# Title\n\n{prose}\n\n{code}")
            self.assertIn("nothing in bold", out)

    def test_code_in_bold_words_is_shown_whole_in_the_skim_view(self):
        code, out = self.check("# Title\n\nThe rule is narrow. It says more here. **It covers only `src/**/*.ts` files.** Nothing else.\n", "--skim")
        self.assertIn("    bold: It covers only `src/**/*.ts` files.\n", out)
        code, out = self.check("# Title\n\nThe rule is narrow.\n\n```\nf(**a, **b)\n```\n", "--skim")
        self.assertNotIn("bold:", out)

    def test_a_list_in_a_code_block_is_not_a_run_of_bullets(self):
        yaml = "```yaml\nsteps:\n" + "".join(f"  - run: step{i}\n" for i in range(10)) + "```\n"
        code, out = self.check("# Title\n\n## Install\n\n**Run the steps below.** They run in order.\n\n" + yaml)
        self.assertNotIn("bullets in a row", out)

    def test_the_skim_view_leaves_out_the_lines_of_a_code_block(self):
        code, out = self.check("# Title\n\n## Install\n\n**Run the command below.** It installs the tool.\n\n```sh\n/plugin install explain\n```\n", "--skim")
        self.assertIn("**Run the command below.**", out)
        self.assertNotIn("/plugin install explain", out)

    def test_a_long_paragraph_after_a_code_block_is_still_listed(self):
        code, out = self.check(f"# Title\n\n**Run it.** It works.\n\n```sh\nmake\n```\n\n{LONG}\n")
        self.assertIn("paragraph of 61 words", out)


if __name__ == "__main__":
    unittest.main()
