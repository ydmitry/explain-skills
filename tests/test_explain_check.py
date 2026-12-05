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

    def test_after_a_read_the_sentence_check_is_left_out(self):
        self.text.write_text(GOOD)
        run("deslop-prose/scripts/prose_check.py", "start", self.text)
        self.text.write_text(GOOD.replace("5 times", "7 times"))
        code, out = run(E, self.text, "--after-read")
        self.assertEqual(code, 0)
        self.assertIn("sentences: not checked after a read", out)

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


if __name__ == "__main__":
    unittest.main()
