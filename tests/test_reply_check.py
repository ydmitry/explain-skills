import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "hooks" / "reply_check.py"
LONG = " ".join(["word"] * 70) + "."
SHORT = "The fix is in. **All 8 checks pass** after it, where 3 passed before."


def check(text):
    done = subprocess.run([sys.executable, str(SCRIPT), "-"], input=text, capture_output=True, text=True)
    return done.returncode, done.stdout


def hook(text, active=False):
    event = {"hook_event_name": "Stop", "stop_hook_active": active, "last_assistant_message": text}
    done = subprocess.run([sys.executable, str(SCRIPT), "--hook"], input=json.dumps(event), capture_output=True, text=True)
    return done.returncode, done.stdout


class Reply(unittest.TestCase):
    def test_a_short_reply_passes(self):
        code, out = check(SHORT)
        self.assertEqual(code, 0)
        self.assertTrue(out.strip().splitlines()[-1].startswith("OK: nothing to fix"))

    def test_a_paragraph_over_sixty_words_is_a_problem(self):
        code, out = check("**The point.**\n\n" + LONG)
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM long-paragraph", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith("FIX: 1 problem"))

    def test_a_long_reply_with_nothing_in_bold_is_a_problem(self):
        text = "\n\n".join(" ".join(["word"] * 45) + "." for _ in range(3))
        self.assertIn("PROBLEM nothing-stands-out", check(text)[1])

    def test_a_reply_over_three_hundred_words_needs_headings(self):
        text = "\n\n".join("**Point.** " + " ".join(["word"] * 50) + "." for _ in range(7))
        self.assertIn("PROBLEM no-sections", check(text)[1])
        self.assertNotIn("no-sections", check("## One\n\n" + text.replace("\n\n**Point.** word word", "\n\n## More\n\n**Point.** word word", 3))[1])

    def test_a_name_and_value_pair_in_prose_is_a_problem(self):
        out = check("The check ran and gave errors=0 and problems=2 at the end.")[1]
        self.assertIn("PROBLEM name-value", out)
        self.assertIn("errors=0", out)

    def test_a_pair_in_code_or_in_a_link_is_none(self):
        text = "Run `check --max=3` and open https://example.com/?page=2 to see it.\n\n```\nerrors=0\n```\n"
        self.assertNotIn("name-value", check(text)[1])

    def test_code_and_tables_are_not_paragraphs(self):
        text = "**Result.**\n\n```\n" + LONG + "\n```\n\n| a | " + LONG + " |\n"
        self.assertEqual(check(text)[0], 0)

    def test_a_long_bullet_is_a_long_paragraph(self):
        self.assertIn("long-paragraph", check("**Point.**\n\n- " + LONG)[1])


class Hook(unittest.TestCase):
    def test_a_clean_reply_lets_the_turn_end(self):
        code, out = hook(SHORT)
        self.assertEqual((code, out.strip()), (0, ""))

    def test_a_reply_with_a_problem_is_sent_back_with_what_to_fix(self):
        code, out = hook("**The point.**\n\n" + LONG)
        got = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(got["decision"], "block")
        self.assertIn("long-paragraph", got["reason"])
        self.assertIn("whole reply again", got["reason"])

    def test_a_reply_that_was_already_sent_back_once_ends_the_turn(self):
        code, out = hook("**The point.**\n\n" + LONG, active=True)
        self.assertEqual((code, out.strip()), (0, ""))

    def test_an_event_that_is_not_json_ends_the_turn(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "--hook"], input="not json", capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, ""))


if __name__ == "__main__":
    unittest.main()
