"""Every script that reads a Markdown text ends a code block where Markdown does: at a bare fence of the block's own sign,
as long as the one that opened it or longer. So four backticks can show three, and `~~~` can show backticks."""
import tempfile
import unittest
from pathlib import Path

from util import run

# lines that mean something to one script or another, and nothing inside a code block
HELD = '## A heading\n\nFigure: A mark that is code.\n\n"a quote of five words" and ![x](code.png), we delve into 77 [things](t.md).\n'
PLAIN = f"```\n.\n{HELD}\n.\n```"
BLOCKS = {
    "four backticks hold a block of three": f"````markdown\n```\n{HELD}\n```\n````",
    "four backticks hold a line of three": f"````\n```\n{HELD}\n.\n````",
    "tildes hold a line of backticks": f"~~~\n```\n{HELD}\n.\n~~~",
    "backticks hold a line of tildes": f"```\n~~~\n{HELD}\n.\n```",
    "a fence with something behind it closes nothing": f"```\n```+\n{HELD}\n.\n```",
}
TEXT = """# The guard

## What changed

The guard runs first.

BLOCK

They wrote "the database was down all night long" 99 times.

![a picture](nice.png)

Figure: The guard runs first, the parser second.

We delve into it.

## What came after

"""
SLIDES = TEXT[:TEXT.index("They wrote")] + "Takeaway: The guard is first.\n\n## What came after\n\nNothing.\n\nTakeaway: Nothing came.\n"
CHECKS = "check-sources/scripts/check_sources.py"
READERS = (  # the script, its arguments, the text, and what its report says of the part after the block
    (CHECKS, ("shown", "t.md", "--source", "notes.md"), TEXT, ("NOT FOUND line 18:", "PICTURE line 20:", "Checked: 1 quote,")),
    (CHECKS, ("numbers", "t.md", "--source", "notes.md"), TEXT, ("line 18: 99 |", "1 line with a number to check.")),
    ("draw-figures/scripts/figures.py", ("marks", "t.md"), TEXT, ("line 22", "1 mark, 0 drawn.")),
    ("explain-well/scripts/evidence.py", ("t.md",), TEXT, ("What came after",)),
    ("deslop-prose/scripts/prose_check.py", ("scan", "t.md"), TEXT, ("LINE 24 ", "Found 1 known tell")),
    ("slide-writing/scripts/slide_check.py", ("t.md",), SLIDES, ("Checked: 2 slides",)),
    ("render-presentation/scripts/present.py", ("t.md",), SLIDES, ("2 slides",)),
    ("render-presentation/scripts/presentation_check.py", ("t.html", "t.md", "--no-measure"), SLIDES, ("OK: nothing to fix",)),
    ("../hooks/reply_check.py", ("t.md",), TEXT + "word " * 70, ("70 words (over 60)", "FIX: ")),
)


class Fences(unittest.TestCase):
    def report(self, script, args, text) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "t.md").write_text(text)
            (Path(tmp) / "notes.md").write_text("The parser ran first.\n")
            if "t.html" in args:
                run("render-presentation/scripts/present.py", "t.md", cwd=tmp)
            return run(script, *args, cwd=tmp)[1].replace(str(Path(tmp).resolve()), "").replace(tmp, "")

    def test_a_block_that_shows_a_fence_is_read_as_any_other_block(self):
        for script, args, text, said in READERS:
            plain = self.report(script, args, text.replace("BLOCK", PLAIN))
            for words in said:
                self.assertIn(words, plain, script)
            for name, block in BLOCKS.items():
                with self.subTest(script=script, command=args[0], block=name):
                    self.assertEqual(self.report(script, args, text.replace("BLOCK", block)), plain)

    def test_a_fence_that_is_indented_inside_a_block_is_part_of_it(self):
        # a prompt template that shows a command; render-page ends the block there, so the two scripts for slides are left out
        block = f"```\nRun this:\n    ```\n{HELD}\n```"
        for script, args, text, _ in READERS:
            if "render-presentation" not in script:
                with self.subTest(script=script, command=args[0]):
                    self.assertEqual(self.report(script, args, text.replace("BLOCK", block)), self.report(script, args, text.replace("BLOCK", PLAIN)))

    def test_a_block_in_a_list_ends_at_its_own_fence(self):
        out = self.report(*READERS[0][:2], "1. Run it:\n\n      ```sh\n      npm ci\n    ```\n\n2. They wrote \"the database was down all night long\".\n")
        self.assertIn("NOT FOUND line 7:", out)

    def test_a_line_that_opens_with_code_in_three_backticks_is_no_fence(self):
        out = self.report(*READERS[0][:2], "```npm ci``` installs it.\n\nThey wrote \"the database was down all night long\".\n")
        self.assertIn("NOT FOUND line 3:", out)


if __name__ == "__main__":
    unittest.main()
