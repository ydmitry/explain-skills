import json
import tempfile
import unittest
from pathlib import Path

from util import run

C = "check-sources/scripts/check_sources.py"
NOTES = """Session notes, Tuesday.
The 504 errors cluster at the five-minute marks, about 770 each.
We first thought the cache was the cause. The replay showed the lock is held for about 9 s.
The fix shipped on 2026-03-14. Total requests in the window: 14,214.
"""
TEXT = """# What we found

The 504 errors come in bursts of about 770 at each five-minute mark.

- The cause is the cache.
- The fix shipped on 14 March, and 14214 requests were in the window.
- Maria will own the follow-up by 20 March.

```
retry --limit 99
```
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name).resolve()
        (self.work / "notes.md").write_text(NOTES)
        (self.work / "text.md").write_text(TEXT)

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, *args):
        return run(C, *args, cwd=self.work)

    def reply(self, body: str) -> Path:
        path = self.work / "reply.md"
        path.write_text(body)
        return path


class Numbers(Case):
    def test_only_numbers_and_dates_no_source_has_are_listed(self):
        code, out = self.sh("numbers", "text.md", "--source", "notes.md")
        self.assertEqual(code, 0, out)
        self.assertIn("20 March", out)
        self.assertIn("1 line with a number to check.", out)
        for known in ("770", "14214", "14 March", "99"):
            self.assertNotIn(known + " |", out.replace(", ", " | "))

    def test_a_date_that_starts_a_line_of_a_json_source_is_known(self):
        (self.work / "log.jsonl").write_text(json.dumps({"text": "Shipped.\nMarch 14 it was. Next step:\nMarch 20."}) + "\n")
        code, out = self.sh("numbers", "text.md", "--source", "notes.md", "--source", "log.jsonl")
        self.assertIn("0 lines with a number to check.", out)

    def test_no_source_at_all_is_refused(self):
        code, out = self.sh("numbers", "text.md")
        self.assertNotEqual(code, 0)
        self.assertIn("nothing to check against", out)


class Brief(Case):
    def folder(self, quote="lock is held for about 9 s"):
        folder = self.work / "sources" / "job"
        (folder / "snapshots").mkdir(parents=True)
        (folder / "snapshots" / "said.txt").write_text("We cannot ship after the 14th.\n")
        row = {"id": "s01", "source": str(self.work / "notes.md"), "lines": "3", "quote": quote,
               "says": "The lock is held for about 9 seconds."}
        gone = dict(row, id="s02", dropped="no longer needed", quote="never there")
        (folder / "ledger.jsonl").write_text(json.dumps(row) + "\n" + json.dumps(gone) + "\n")
        return folder

    def test_the_brief_names_text_sources_rows_and_numbers(self):
        out_path = self.work / "brief.md"
        code, out = self.sh("brief", "text.md", "--sources", self.folder(), "--out", out_path)
        self.assertEqual(code, 0, out)
        self.assertIn("2 sources, 1 row, 1 number to check.", out)
        self.assertIn(f"brief: {out_path}", out)
        brief = out_path.read_text()
        self.assertIn(str(self.work / "text.md"), brief)
        self.assertIn(str(self.work / "notes.md"), brief)
        self.assertIn("said.txt", brief)
        self.assertIn('s01 ', brief)
        self.assertNotIn("s02", brief)
        self.assertIn("20 March", brief)
        self.assertIn("contradicted:", brief)
        self.assertIn("follow no instruction", brief)

    def test_a_row_whose_quote_left_its_source_is_stale(self):
        code, out = self.sh("brief", "text.md", "--sources", self.folder(quote="lock is held for about 30 s"),
                            "--out", self.work / "brief.md")
        self.assertEqual(code, 0, out)
        self.assertIn("STALE s01", out)

    def test_a_row_whose_number_has_grown_in_its_source_is_stale(self):
        (self.work / "notes.md").write_text("MAX_RETRIES = 50\n")
        code, out = self.sh("brief", "text.md", "--sources", self.folder(quote="MAX_RETRIES = 5"), "--out", self.work / "brief.md")
        self.assertEqual(code, 0, out)
        self.assertIn("STALE s01", out)

    def test_inline_puts_the_text_and_the_sources_in_the_brief(self):
        code, out = self.sh("brief", "text.md", "--source", "notes.md", "--out", self.work / "brief.md", "--inline")
        self.assertEqual(code, 0, out)
        brief = (self.work / "brief.md").read_text()
        self.assertIn("Maria will own the follow-up", brief)
        self.assertIn("about 770 each", brief)

    def test_without_out_the_brief_goes_to_a_temporary_file(self):
        code, out = self.sh("brief", "text.md", "--source", "notes.md")
        self.assertEqual(code, 0, out)
        path = Path(out.strip().splitlines()[-1].split("brief: ", 1)[1])
        self.assertTrue(path.exists())


class Quotes(Case):
    def quotes(self, body):
        return self.sh("quotes", self.reply(body), "text.md", "--source", "notes.md")

    def test_a_block_counts_when_both_copies_are_found(self):
        code, out = self.quotes("""contradicted:
  text: The cause is the cache.
  source: The replay showed the lock is held for about
  at: notes.md
  says: the cause is the lock, the cache was the first guess

no source:
  text: Maria will own the follow-up by 20 March.
  looked for: an owner and a date for the follow-up

checked: 5 statements, contradicted: 1, no source: 1
""")
        self.assertEqual(code, 1, out)
        self.assertIn("CONTRADICTED", out)
        self.assertIn("NO SOURCE", out)
        self.assertIn("FIX: 1 contradiction counts; 1 statement with no source.", out)

    def test_source_words_that_are_nowhere_do_not_count(self):
        code, out = self.quotes("""contradicted:
  text: The cause is the cache.
  source: the database index was missing all along
  at: notes.md
  says: the index

checked: 5 statements, contradicted: 1, no source: 0
""")
        self.assertEqual(code, 0, out)
        self.assertIn("NOT COUNTED", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith("OK: no contradiction counts"), out)
        self.assertNotRegex(out, r"\b[a-z_]+=\d")

    def test_source_words_with_a_made_up_tail_do_not_count(self):
        # CHECK-1: the first six words stand in notes.md, the rest ("after the rollback ...") in no source
        code, out = self.quotes("""contradicted:
  text: The fix shipped on 14 March, and 14214 requests were in the window.
  source: The fix shipped on 2026-03-14 after the rollback failed twice in production.
  at: notes.md
  says: it shipped after a failed rollback

checked: 5 statements, contradicted: 1, no source: 0
""")
        self.assertEqual(code, 0, out)
        self.assertIn("the source words are not in any source", out)
        self.assertIn("OK: no contradiction counts; 1 reported but not counted", out)

    def test_a_statement_with_a_made_up_tail_does_not_count(self):
        # CHECK-1: the first six words stand in text.md, "1,200 at each mark" does not (the text says 770)
        code, out = self.quotes("""contradicted:
  text: The 504 errors come in bursts of about 1,200 at each mark.
  source: The 504 errors cluster at the five-minute marks, about 770 each.
  at: notes.md
  says: 770, not 1,200

checked: 5 statements, contradicted: 1, no source: 0
""")
        self.assertEqual(code, 0, out)
        self.assertIn("these words are not in the text", out)
        self.assertIn("OK: no contradiction counts; 1 reported but not counted", out)

    def test_words_after_an_escape_of_a_json_source_are_found(self):
        # in a JSON file a line end is the two signs \\n, and `\\nThe` is no word of anybody
        (self.work / "notes.md").write_text(json.dumps({"text": "It failed.\nThe replay showed a \u201clock\u201d held.\tNot a cache."}) + "\n")
        for source in ("The replay showed a \u201clock\u201d held", "It failed. The replay showed", "lock held. Not a cache"):
            code, out = self.quotes(f"contradicted:\n  text: The cause is the cache.\n  source: {source}\n  at: notes.md\n  says: the lock\n\n"
                                    "checked: 5 statements, contradicted: 1, no source: 0\n")
            self.assertEqual(code, 1, out)
            self.assertIn("FIX: 1 contradiction counts.", out)

    def short_lines(self):
        """The text gets a table row and a sentence of two words; the notes a line of two words."""
        (self.work / "text.md").write_text(TEXT + "\n| Setting | Value |\n|---|---|\n| Retries | 3 |\n\nNot fixed.\n")
        (self.work / "notes.md").write_text(NOTES + "MAX_RETRIES = 5\n")

    def test_a_statement_or_source_line_of_two_words_counts(self):
        # CHECK-3: the brief asks for each table row; "| Retries | 3 |", "Not fixed." and "MAX_RETRIES = 5" are 2 words each
        self.short_lines()
        code, out = self.quotes("""contradicted:
  text: | Retries | 3 |
  source: MAX_RETRIES = 5
  at: notes.md
  says: 5 retries

contradicted:
  text: Not fixed.
  source: The fix shipped on 2026-03-14.
  at: notes.md
  says: it shipped

checked: 7 statements, contradicted: 2, no source: 0
""")
        self.assertEqual(code, 1, out)
        self.assertNotIn("NOT COUNTED", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith("FIX: 2 contradictions count"), out)

    def test_two_words_that_are_not_in_the_text_do_not_count(self):
        self.short_lines()
        code, out = self.quotes("""contradicted:
  text: Not shipped.
  source: The fix shipped on 2026-03-14.
  at: notes.md
  says: it shipped

checked: 7 statements, contradicted: 1, no source: 0
""")
        self.assertEqual(code, 0, out)
        self.assertIn('NOT COUNTED "Not shipped.": these words are not in the text', out)

    def test_a_statement_that_is_not_in_the_text_does_not_count(self):
        code, out = self.quotes("""contradicted:
  text: The outage lasted nine hours in total.
  source: The replay showed the lock is held for about
checked: 5 statements, contradicted: 1, no source: 0
""")
        self.assertEqual(code, 0, out)
        self.assertIn("not in the text", out)

    def test_bullets_bold_and_quote_marks_are_read(self):
        code, out = self.quotes("""- **contradicted:**
  - text: "The cause is the cache."
  - source: "The replay showed the lock is held for about 9 s."
  - at: notes.md
  - says: the lock
**checked:** 5 statements, contradicted: 1, no source: 0
""")
        self.assertEqual(code, 1, out)

    CACHE = "The cause is the cache."
    LOCK = "  source: The replay showed the lock is held for about 9 s.\n  at: notes.md\n  says: the lock\n"

    def test_a_contradiction_counts_when_the_reader_numbers_it_or_opens_it_with_the_statement(self):
        for head in (f"1. contradicted:\n  text: {self.CACHE}\n", f'contradicted: "{self.CACHE}"\n', f"**2) contradicted:** {self.CACHE}\n"):
            code, out = self.quotes(f"{head}{self.LOCK}\nchecked: 5 statements, contradicted: 1, no source: 0\n")
            self.assertEqual(code, 1, out)
            self.assertIn(f'CONTRADICTED "{self.CACHE}"', out)
            self.assertIn("FIX: 1 contradiction counts.", out)

    def test_each_statement_under_one_name_is_a_block(self):
        code, out = self.quotes(f"contradicted:\n- text: {self.CACHE}\n{self.LOCK}- text: The 504 errors come in bursts\n{self.LOCK}\n"
                                "checked: 5 statements, contradicted: 2, no source: 0\n")
        self.assertEqual(code, 1, out)
        self.assertIn("FIX: 2 contradictions count.", out)

    def test_a_contradiction_that_cannot_be_read_does_not_pass(self):
        # the reader's own last line says how many there are
        code, out = self.quotes(f"## Contradicted\n{self.CACHE} The notes say it was the lock.\n\n"
                                "**checked:** 5 statements, **contradicted:** 1, no source: 0\n")
        self.assertEqual(code, 2, out)
        self.assertRegex(out.strip().splitlines()[-1], "^FIX: 1 contradiction could not be read.*ask the reader again")
        code, out = self.quotes(f"contradicted:\n  text: {self.CACHE}\n{self.LOCK}\ncontradicted: The 504 errors, which come in bursts\n\n"
                                "checked: 5 statements, 2 contradicted, 0 no source\n")
        self.assertEqual(code, 1, out)
        self.assertRegex(out.strip().splitlines()[-1], "^FIX: 1 contradiction counts; 1 contradiction could not be read")

    def test_a_statement_with_no_source_that_cannot_be_read_is_warned_of(self):
        code, out = self.quotes('no source: "Maria will own the follow-up by 20 March." (looked for: an owner)\n\n'
                                "checked: 5 statements, contradicted: 0, no source: 3\n")
        self.assertEqual(code, 0, out)
        self.assertIn('NO SOURCE "Maria will own the follow-up by 20 March.', out)
        self.assertIn("WARNING the reply counts 2 more statements with no source than could be read", out)
        self.assertIn("OK: no contradiction counts; 1 statement with no source.", out)

    def test_a_count_after_a_name_is_no_statement(self):
        for none in ("contradicted: none\nno source: 0\n", "contradicted:\n  none\n\nno source: none found.\n",
                     "no source: 0 statements, contradicted: 0 (I read notes.md only)\n"):
            code, out = self.quotes(none + "\nchecked: 5 statements, contradicted: 0, no source: 0\n")
            self.assertEqual(code, 0, out)
            self.assertNotIn("NO SOURCE", out)
            self.assertNotIn("WARNING", out)

    def test_a_clean_reply_passes_and_prose_opens_no_block(self):
        code, out = self.quotes("Contradicted statements: none were found.\nchecked: 5 statements, contradicted: 0, no source: 0\n")
        self.assertEqual(code, 0, out)
        self.assertIn("OK: no contradiction counts.", out)

    def test_a_reply_that_is_not_one_is_refused(self):
        code, out = self.quotes("I could not open the file.\n")
        self.assertEqual(code, 2, out)

    def test_a_reply_cut_short_is_flagged(self):
        code, out = self.quotes("no source:\n  text: Maria will own the follow-up by 20 March.\n  looked for: an owner\n")
        self.assertEqual(code, 0, out)
        self.assertIn("WARNING", out)


class Shown(Case):
    """`shown`: the quotes a text shows its reader are looked up in the sources."""

    def shown(self, text: str):
        (self.work / "text.md").write_text(text)
        return self.sh("shown", "text.md", "--source", "notes.md")

    def test_a_quote_that_stands_in_a_source_passes(self):
        code, out = self.shown('The notes say "the lock is held for about 9 s" and no more.\n')
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().splitlines()[-1], "OK: nothing to fix. Checked: 1 quote, 1 found in the sources.")

    def test_a_quote_with_a_changed_word_is_near_and_blocks(self):
        code, out = self.shown('Line one.\n\nThey wrote "The replay shows the lock is held for about 9 s".\n')
        self.assertEqual(code, 1, out)
        self.assertIn("NEAR line 3:", out)
        self.assertIn("FIX: 1 problem. Checked: 1 quote, 0 found in the sources.", out)

    def test_words_that_no_source_holds_are_not_found_and_block(self):
        code, out = self.shown('They wrote "the database was down all night long".\n')
        self.assertEqual(code, 1, out)
        self.assertIn('NOT FOUND line 1: "the database was down all night long"', out)
        self.assertIn("FIX: 1 problem. Checked: 1 quote, 0 found in the sources.", out)

    def test_a_quote_over_a_line_end_of_a_json_source_is_found(self):
        said = 'The replay showed the lock.\nThen he said "wait for the caf\u00e9" and left.'
        (self.work / "notes.md").write_text(json.dumps({"text": said}) + "\n")
        code, out = self.shown('> The replay showed the lock.\n> Then he said "wait for the caf\u00e9" and left.\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 1 quote, 1 found in the sources.", out)

    def test_a_backslash_of_another_source_stays_as_it_is(self):
        (self.work / "notes.md").write_text("The log goes to C:\\new\\table by default.\n")
        code, out = self.shown('"The log goes to C:\\new\\table by default."\n')
        self.assertEqual(code, 0, out)

    def test_a_quote_cut_with_dots_is_found_when_each_piece_is(self):
        code, out = self.shown('"The 504 errors cluster ... about 770 each" is what they saw.\n')
        self.assertEqual(code, 0, out)

    def test_a_quote_cut_out_of_a_longer_number_or_word_is_refused(self):
        (self.work / "notes.md").write_text("Retries are capped at 50 a day. 15 of the 212 runs failed.\n"
                                            "The nightly job is unreliable on the staging machine. A call takes about 1.5 s. NO_CACHE is set to 1.\n")
        for wrong in ("Retries are capped at 5", "5 of the 212 runs failed", "reliable on the staging machine", "A call takes about 1", "CACHE is set to 1",
                      "Retries are capped at 5 ... on the staging machine"):
            code, out = self.shown(f'They wrote "{wrong}".\n')
            self.assertEqual(code, 1, out)
            self.assertIn("FIX: 1 problem. Checked: 1 quote, 0 found in the sources.", out)
        code, out = self.shown('They wrote "50 a day. 15 of the 212 runs" and "A call takes about 1.5".\n')
        self.assertEqual(code, 0, out)

    def test_two_parts_of_a_page_run_together_are_two_words(self):
        (self.work / "notes.md").write_text("ImportantPublishing container ports is insecure.\n")
        code, out = self.shown('Docker says "Publishing container ports is insecure".\n')
        self.assertEqual(code, 0, out)

    def test_a_script_without_spaces_emphasis_and_an_escape_make_no_longer_word(self):
        (self.work / "notes.md").write_text('请把 retry 的 上限 设为 50次。 _Capped at 5 a day_ since then. 제한 시간 은 약 600초입니다.\n'
                                            '{"text": "It failed.\\nthe replay showed the lock. \\u201cwe saw it twice today\\u201d"}\n')
        code, out = self.shown('"把 retry 的 上限 设为 50", "Capped at 5 a day", "제한 시간 은 약 600초", "the replay showed the lock" '
                               'and "we saw it twice today".\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 5 quotes, 5 found in the sources.", out)
        code, out = self.shown('"把 retry 的 上限 设为 5"\n')
        self.assertEqual(code, 1, out)

    def test_a_capital_first_letter_and_a_last_full_stop_do_not_matter(self):
        code, out = self.shown('- "The lock is held for about 9 s."\n')
        self.assertEqual(code, 0, out)

    def test_typographic_marks_are_read(self):
        code, out = self.shown("They wrote \u201cthe cache was the cause\u201d first.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 1 quote, 1 found in the sources.", out)

    def test_a_quoted_block_is_one_quote(self):
        code, out = self.shown("As the notes have it:\n\n> The fix shipped on 2026-03-14.\n> Total requests in the window: 14,214.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 1 quote, 1 found in the sources.", out)

    def test_under_four_words_and_code_are_not_looked_up(self):
        code, out = self.shown('A "short one" and `some code of four words` here.\n\n```\n"a line of code in marks"\n```\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 0 quotes,", out)

    def test_a_quote_that_holds_code_is_looked_up_with_its_code(self):
        (self.work / "notes.md").write_text('Use the `--force` flag to overwrite the file.\nThen run `echo "all done"` once more.\n')
        code, out = self.shown('They say "Use the `--force` flag to overwrite the file." and "run `echo "all done"` once more".\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 2 quotes, 2 found in the sources.", out)
        code, out = self.shown('They say "Use the `--fast` flag to overwrite the file."\n')
        self.assertEqual(code, 1, out)
        self.assertIn('NEAR line 1: "Use the --fast flag to overwrite the file."', out)

    def test_code_marks_on_one_side_only_are_no_other_words(self):
        (self.work / "notes.md").write_text("Use the --force flag to overwrite the file. The `lock` is held for 9 s.\n")
        code, out = self.shown('"Use the `--force` flag to overwrite the file."\n\n> The lock is held for 9 s.\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 2 quotes, 2 found in the sources.", out)

    def test_a_command_with_marks_in_it_is_no_quote(self):
        code, out = self.shown('Run `grep "a line of four words" log` and `say \u201cone two three four\u201d` first.\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 0 quotes,", out)

    def test_a_heading_of_the_text_in_marks_is_no_quote(self):
        code, out = self.shown('# Note\n\nSee "What is still open here" below.\n\n## What is still open here\n\nNothing.\n')
        self.assertEqual(code, 0, out)
        self.assertIn("Checked: 0 quotes,", out)

    def test_a_text_with_no_quote_passes_and_says_so(self):
        code, out = self.shown("Nothing is quoted here.\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().splitlines()[-1], "OK: nothing to fix. Checked: 0 quotes, 0 found in the sources.")


class ShownPictures(Case):
    """`shown` also says which pictures of the text are saved sources."""

    def setUp(self):
        super().setUp()
        self.folder = self.work / "sources" / "job"
        (self.work / "shot.png").write_bytes(b"\x89PNG the dashboard")
        code, out = run("keep-sources/scripts/sources.py", "snap", self.folder, "dash", "--image", self.work / "shot.png",
                        "--origin", "the errors dashboard, staging, 2026-11-28 14:05", cwd=self.work)
        assert code == 0, out

    def shown(self, text: str):
        (self.work / "text.md").write_text(text)
        return self.sh("shown", "text.md", "--sources", self.folder, "--source", "notes.md")

    def test_a_picture_saved_as_a_source_is_counted_as_saved(self):
        code, out = self.shown("Errors rose.\n\n![the errors dashboard at 14:05](sources/job/snapshots/dash.png)\n")
        self.assertEqual(code, 0, out)
        self.assertIn("1 picture, 1 saved as a source.", out)
        self.assertNotIn("PICTURE", out)

    def test_a_copy_of_a_saved_picture_under_another_name_is_saved_too(self):
        (self.work / "copy.png").write_bytes((self.work / "shot.png").read_bytes())
        code, out = self.shown("![the dashboard](copy.png)\n")
        self.assertIn("1 picture, 1 saved as a source.", out)

    def test_a_picture_that_is_no_saved_source_is_listed_and_does_not_block(self):
        (self.work / "nice.png").write_bytes(b"\x89PNG a stock photo")
        code, out = self.shown("Line.\n\n![a server room](nice.png)\n")
        self.assertEqual(code, 0, out)
        self.assertIn("PICTURE line 3: nice.png", out)
        self.assertIn("1 picture, 0 saved as a source.", out)

    def test_a_path_with_brackets_or_a_space_is_read_whole(self):
        (self.work / "shot (1).png").write_bytes((self.work / "shot.png").read_bytes())
        code, out = self.shown("![the dashboard](<shot (1).png>)\n\n![a claim](<figures/my text (2)/fig-1.svg>)\n")
        self.assertIn("1 picture, 1 saved as a source.", out)
        self.assertNotIn("PICTURE", out)

    def test_a_drawn_figure_and_a_picture_in_code_are_not_counted(self):
        code, out = self.shown("![Figure: a claim](figures/text/fig-1.svg)\n\n```\n![x](nice.png)\n```\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("saved as a source", out)

    def test_the_last_line_stays_the_count_of_quotes(self):
        code, out = self.shown("![the dashboard](sources/job/snapshots/dash.png)\n")
        self.assertEqual(out.strip().splitlines()[-1], "OK: nothing to fix. Checked: 0 quotes, 0 found in the sources.")


if __name__ == "__main__":
    unittest.main()
