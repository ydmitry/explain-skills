import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from util import SKILLS, run

S = "keep-sources/scripts/sources.py"
CONFIG = """# retry settings
MAX_RETRIES = 5
# a first violation is forgiven when you cure it
# prior to 7 days after the notice
TIMEOUT_S = 600
total rows: 14,214
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name).resolve()
        self.folder = self.work / "sources" / "job"
        (self.work / "config.py").write_text(CONFIG)

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, *args, stdin=None):
        return run(S, *args, cwd=self.work, stdin=stdin)

    def rows(self):
        return [json.loads(line) for line in (self.folder / "ledger.jsonl").read_text().splitlines()]

    def add(self, quote, says, *more, source="config.py"):
        return self.sh("add", self.folder, "--source", source, "--quote", quote, "--says", says, *more)


class Add(Case):
    def test_a_quote_is_looked_up_and_its_line_recorded(self):
        code, out = self.add("MAX_RETRIES = 5", "A failed charge is retried 5 times.")
        self.assertEqual(code, 0, out)
        row = self.rows()[0]
        self.assertEqual((row["id"], row["lines"], row["quote"]), ("s01", "2", "MAX_RETRIES = 5"))
        self.assertEqual(row["source"], str(self.work / "config.py"))

    def test_a_quote_may_run_over_a_line_end(self):
        code, out = self.add("when you cure it # prior to 7 days after", "A first violation is forgiven within 7 days.")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.rows()[0]["lines"], "3-4")

    def test_a_retyped_quote_is_refused_and_the_closest_line_named(self):
        code, out = self.add("MAX_RETRIES = 3", "It retries 3 times.")
        self.assertEqual(code, 1)
        self.assertIn("copy it from the file", out)
        self.assertIn("closest line is 2", out)
        self.assertFalse((self.folder / "ledger.jsonl").exists())

    def test_a_number_the_quote_does_not_hold_is_refused(self):
        code, out = self.add("prior to 7 days after", "A violation is forgiven within 30 days.")
        self.assertEqual(code, 1)
        self.assertIn("30", out)

    def test_a_quote_cut_out_of_a_longer_number_or_word_is_refused(self):
        (self.work / "src.txt").write_text("MAX_RETRIES = 50\n15 failed, 212 passed\nThe test is unreliable on CI.\n"
                                           "port 8080\nlatency 1.5 s\n")
        for quote, says in [("MAX_RETRIES = 5", "A failed charge is retried 5 times."),
                            ("5 failed, 212 passed", "5 tests failed and 212 passed."),
                            ("reliable on CI.", "The test is reliable on CI."),
                            ("port 80", "The service listens on port 80."),
                            ("latency 1", "The latency is 1 s."),
                            ("5 s", "It takes 5 s.")]:
            with self.subTest(quote=quote):
                code, out = self.add(quote, says, source="src.txt")
                self.assertEqual(code, 1, out)
                self.assertIn("copy it from the file", out)
        self.assertFalse((self.folder / "ledger.jsonl").exists())

    def test_a_quote_may_end_before_a_comma_or_a_full_stop(self):
        (self.work / "src.txt").write_text("15 failed, 212 passed\nThe limit is 5. Then it stops.\nlatency 1.5 s\n")
        for quote, says in [("15 failed", "15 tests failed."), ("The limit is 5", "The limit is 5."),
                            ("latency 1.5", "The latency is 1.5 s.")]:
            with self.subTest(quote=quote):
                code, out = self.add(quote, says, source="src.txt")
                self.assertEqual(code, 0, out)

    def test_a_quote_from_a_text_without_spaces_is_exact(self):
        (self.work / "src.txt").write_text("默认超时时间为600秒，最多重试五十次。\n既定のtimeoutは600秒です。\nระบบหมดเวลาหลังจาก600วินาที\n"
                                           "재시도 횟수는 5회이고 제한 시간은 600초입니다.\n")
        for quote, says in [("600秒", "The timeout is 600 seconds."), ("超时时间为600秒", "超时时间是600秒。"),
                            ("重试五十次", "It retries fifty times."), ("timeoutは600", "The timeout is 600."),
                            ("หมดเวลาหลังจาก600", "It times out after 600."), ("600초", "The limit is 600 seconds."),
                            ("재시도 횟수", "The text names a retry count.")]:
            with self.subTest(quote=quote):
                code, out = self.add(quote, says, source="src.txt")
                self.assertEqual(code, 0, out)

    def test_a_number_or_a_word_is_not_cut_in_a_text_without_spaces_either(self):
        (self.work / "src.txt").write_text("默认超时为1600秒，最多重试五十次。\n价格为600万元。\nretimeoutは1.5秒です。\n"
                                           "이 설정은 불가능합니다. 가격은 600만 원입니다.\n")
        for quote in ("600秒", "十次。", "价格为600", "timeoutは1.5", "5秒です", "retimeoutは1", "가능합니다", "가격은 600"):
            with self.subTest(quote=quote):
                code, out = self.add(quote, "It is so.", source="src.txt")
                self.assertEqual(code, 1, out)
                self.assertIn("copy it from the file", out)

    def test_a_number_beside_letters_without_spaces_is_a_number(self):
        (self.work / "src.txt").write_text("默认超时时间为600秒。\n")
        code, out = self.add("默认超时时间为600秒", "默认超时时间为900秒。", source="src.txt")
        self.assertEqual(code, 1, out)
        self.assertIn("has 900", out)
        code, out = self.add("默认超时时间为600秒", "The default timeout is 600 seconds.", source="src.txt")
        self.assertEqual(code, 0, out)

    def test_an_underscore_ends_a_word_only_at_the_edge_of_a_name(self):
        (self.work / "src.md").write_text("Please _never retry_ a charge.\nmax_retry = 5\nNO_CACHE = 1\nrows = 1_000\n")
        code, out = self.add("never retry", "A charge is never retried.", source="src.md")
        self.assertEqual(code, 0, out)
        for quote in ("retry = 5", "_retry = 5", "CACHE = 1", "rows = 1", "max"):
            with self.subTest(quote=quote):
                code, out = self.add(quote, "It is so.", source="src.md")
                self.assertEqual(code, 1, out)

    def test_calc_records_a_number_that_follows(self):
        code, out = self.add("TIMEOUT_S = 600", "The timeout is 10 minutes.", "--calc", "600 s is 10 minutes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.rows()[0]["calc"], "600 s is 10 minutes")

    def test_calc_lets_through_only_the_numbers_it_holds(self):
        code, out = self.add("TIMEOUT_S = 600", "The timeout is 10 minutes and a charge is retried 9 times.",
                             "--calc", "600 s is 10 minutes")
        self.assertEqual(code, 1, out)
        self.assertIn("has 9", out)
        code, out = self.add("MAX_RETRIES = 5", "A charge is retried 7 times.", "--calc", "it follows")
        self.assertEqual(code, 1, out)
        self.assertIn("has 7", out)
        self.assertFalse((self.folder / "ledger.jsonl").exists())

    def test_thousands_separators_do_not_make_a_new_number(self):
        code, out = self.add("total rows: 14,214", "The table has 14214 rows.")
        self.assertEqual(code, 0, out)

    def test_typographic_quotes_in_the_source_match_straight_ones(self):
        (self.work / "note.md").write_text("The lead said “ship on the 14th” and left.\n")
        code, out = self.add('said "ship on the 14th"', "The lead wants it shipped on the 14th.", source="note.md")
        self.assertEqual(code, 0, out)

    def test_near_picks_among_several_places(self):
        (self.work / "log.txt").write_text("status ok\nrun 1\nstatus ok\n")
        code, out = self.add("status ok", "The second run ended ok.", "--near", "3", source="log.txt")
        self.assertEqual(code, 0, out)
        self.assertIn("2 places", out)
        self.assertEqual(self.rows()[0]["lines"], "3")

    def together(self, *calls):
        """Run the calls at the same time, each a command of its own, and wait for all of them."""
        started = [subprocess.Popen([sys.executable, str(SKILLS / S), *map(str, c)], cwd=self.work, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True) for c in calls]
        for p in started:
            out = p.communicate(timeout=60)[0]
            self.assertEqual(p.returncode, 0, out)

    def test_calls_at_the_same_time_keep_every_row_and_every_origin(self):
        self.add("MAX_RETRIES = 5", "It retries 5 times.")
        row = self.rows()[0]  # a long ledger makes each call read and write for long enough to meet the others
        (self.folder / "ledger.jsonl").write_text("".join(json.dumps({**row, "id": f"s{i:02d}"}) + "\n" for i in range(1, 4001)))
        shot = self.work / "shot.png"
        shot.write_bytes(b"\x89PNG")
        self.together(*[("add", self.folder, "--source", "config.py", "--quote", "TIMEOUT_S = 600", "--says", f"Row {i}.", "--calc", f"{i}")
                        for i in range(6)],
                      ("drop", self.folder, "s07", "--why", "x"), ("check", self.folder),
                      *[("snap", self.folder, f"said-{i}", "--text", "x" * 10, "--origin", "y" * 200_000) for i in range(4)],
                      *[("snap", self.folder, f"shot-{i}", "--image", shot, "--origin", "staging") for i in range(2)])
        rows = self.rows()
        self.assertEqual(sorted(r["says"] for r in rows[4000:]), [f"Row {i}." for i in range(6)])
        self.assertEqual(len({r["id"] for r in rows}), 4006)
        self.assertEqual(rows[6]["dropped"], "x")
        self.assertEqual(len(json.loads((self.folder / "snapshots" / "index.json").read_text())), 6)

    def test_a_call_killed_in_the_middle_does_not_hold_up_the_next_one(self):
        self.add("MAX_RETRIES = 5", "It retries 5 times.")
        slow = self.work / "slow.txt"
        subprocess.run(["mkfifo", str(slow)], check=True)
        (self.folder / "ledger.jsonl").write_text(json.dumps({**self.rows()[0], "source": str(slow)}) + "\n")
        held = subprocess.Popen([sys.executable, str(SKILLS / S), "check", str(self.folder)])
        with open(slow, "w"):  # opens when check reads its source, between reading the rows and writing them
            held.kill()
            held.wait()
        self.together(("add", self.folder, "--source", "config.py", "--quote", "TIMEOUT_S = 600", "--says", "It waits 600 s."))
        self.assertEqual([r["id"] for r in self.rows()], ["s01", "s02"])

    def test_a_system_without_file_locks_works_as_before(self):
        code = "import runpy, sys; sys.modules['fcntl'] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
        done = subprocess.run([sys.executable, "-c", code, str(SKILLS / S), "add", str(self.folder), "--source", "config.py",
                               "--quote", "MAX_RETRIES = 5", "--says", "It retries 5 times."], cwd=self.work, capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(len(self.rows()), 1)

    def test_a_missing_source_and_a_long_quote_are_refused(self):
        self.assertEqual(self.add("x y z", "Something.", source="nowhere.txt")[0], 1)
        code, out = self.add(" ".join(["word"] * 41), "Something.")
        self.assertEqual(code, 1)
        self.assertIn("41 words", out)


class Snap(Case):
    def test_text_that_will_not_stay_is_saved_and_can_be_quoted(self):
        code, out = self.sh("snap", self.folder, "test-run-1", "--origin", "make test", stdin="3 failed, 212 passed\n")
        self.assertEqual(code, 0, out)
        self.assertIn("snapshots/test-run-1.txt", out)
        code, out = self.add("3 failed, 212 passed", "Before the fix 3 of 215 tests failed.", "--calc", "3 + 212 = 215",
                             source=self.folder / "snapshots" / "test-run-1.txt")
        self.assertEqual(code, 0, out)
        row = self.rows()[0]
        self.assertEqual((row["source"], row["origin"]), ("snapshots/test-run-1.txt", "make test"))

    def test_a_snapshot_is_named_relative_to_the_folder_too(self):
        self.sh("snap", self.folder, "said", "--text", "We cannot ship after the 14th.")
        code, out = self.add("cannot ship after the 14th", "Shipping after the 14th is not possible.", source="snapshots/said.txt")
        self.assertEqual(code, 0, out)

    def test_a_snapshot_is_not_overwritten_with_other_text(self):
        self.assertEqual(self.sh("snap", self.folder, "page", "--text", "price 10")[0], 0)
        self.assertEqual(self.sh("snap", self.folder, "page", "--text", "price 10")[0], 0)
        code, out = self.sh("snap", self.folder, "page", "--text", "price 12")
        self.assertEqual(code, 1)
        self.assertIn("pick another name", out)

    def test_text_that_is_not_utf_8_is_saved_and_the_lost_characters_are_counted(self):
        page = "Prix : 10 €\r\ncafé, thé\r\n".encode("cp1252")
        for name, more in [("piped", []), ("text", ["--text", page]), ("origin", ["--text", "x", "--origin", "café".encode("latin-1")])]:
            with self.subTest(name):
                done = subprocess.run([sys.executable, str(SKILLS / S), "snap", str(self.folder), name, *more], input=page, capture_output=True)
                self.assertEqual(done.returncode, 0, done.stderr.decode())
                self.assertEqual("3 characters not readable as UTF-8" in done.stdout.decode(), name != "origin", done.stdout)
        self.assertIn("Prix : 10 \ufffd\ncaf\ufffd, th\ufffd", (self.folder / "snapshots" / "piped.txt").read_text())
        (self.work / "page.txt").write_bytes(page)
        code, out = self.sh("snap", self.folder, "piped", "--file", "page.txt")
        self.assertEqual(code, 0, out)
        code, out = self.add("Prix : 10", "It costs 10.", source="snapshots/piped.txt")
        self.assertEqual(code, 0, out)
        self.assertNotIn("character", self.sh("snap", self.folder, "clean", "--text", "café")[1])

    def test_a_file_that_already_lies_in_snapshots_gets_its_origin_and_keeps_its_bytes(self):
        page = self.folder / "snapshots" / "page.txt"
        page.parent.mkdir(parents=True)
        page.write_bytes("café".encode("latin-1"))
        code, out = self.sh("snap", self.folder, "page", "--file", page, "--origin", "https://example.com")
        self.assertEqual(code, 0, out)
        self.assertEqual(page.read_bytes(), b"caf\xe9")
        self.assertIn("https://example.com", (page.parent / "index.json").read_text())

    def test_empty_text_and_an_odd_name_are_refused(self):
        self.assertEqual(self.sh("snap", self.folder, "page", stdin="  \n")[0], 1)
        self.assertEqual(self.sh("snap", self.folder, "my page", "--text", "x")[0], 1)


class ListDropCheck(Case):
    def setUp(self):
        super().setUp()
        self.add("MAX_RETRIES = 5", "A failed charge is retried 5 times.")
        self.add("TIMEOUT_S = 600", "The timeout is 600 seconds.")

    def test_list_shows_the_rows_and_drop_hides_one(self):
        code, out = self.sh("list", self.folder)
        self.assertIn("s01", out)
        self.assertEqual(out.strip().split("\n")[-1], "2 rows.")
        self.assertEqual(self.sh("drop", self.folder, "s01", "--why", "the config was edited")[0], 0)
        code, out = self.sh("list", self.folder)
        self.assertNotIn("s01", out)
        self.assertEqual(out.strip().split("\n")[-1], "1 row, 1 dropped.")
        self.assertIn("the config was edited", self.sh("list", self.folder, "--all")[1])
        self.assertEqual(self.sh("drop", self.folder, "s09", "--why", "x")[0], 1)

    def test_check_passes_and_follows_a_quote_that_moved(self):
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().split("\n")[-1], "OK: nothing to fix. Checked: 2 rows.")
        (self.work / "config.py").write_text("# new first line\n" + CONFIG)
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 0, out)
        self.assertIn("MOVED s01: now lines 3", out)
        self.assertEqual(self.rows()[0]["lines"], "3")

    def test_check_names_a_quote_that_is_gone_and_skips_a_dropped_row(self):
        (self.work / "config.py").write_text(CONFIG.replace("MAX_RETRIES = 5", "MAX_RETRIES = 8"))
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 1)
        self.assertIn("ERROR s01", out)
        self.assertEqual(out.strip().split("\n")[-1], "FIX: 1 problem. Checked: 2 rows.")
        self.assertNotRegex(out, r"\b[a-z_]+=\d")
        self.sh("drop", self.folder, "s01", "--why", "the limit was raised")
        self.assertEqual(self.sh("check", self.folder)[0], 0)

    def test_check_names_a_quote_whose_number_grew(self):
        (self.work / "config.py").write_text(CONFIG.replace("MAX_RETRIES = 5", "MAX_RETRIES = 50"))
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR s01: the quote is no longer in", out)
        self.assertIn("FIX: 1 problem.", out)

    def test_check_refuses_a_number_that_neither_the_quote_nor_the_calc_holds(self):
        rows = self.rows()
        rows[1]["says"] = "The timeout is 10 minutes and a charge is retried 9 times."
        rows[1]["calc"] = "600 s is 10 minutes"
        (self.folder / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR s02: says has 9", out)

    def test_check_refuses_a_row_edited_by_hand(self):
        rows = self.rows()
        rows[1]["says"] = "The timeout is 900 seconds."
        (self.folder / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 1)
        self.assertIn("900", out)

    def test_a_byte_that_is_not_utf_8_in_an_argument_does_not_cost_the_rows(self):
        self.add("MAX_RETRIES = 5", "It is retried 5 times, says the caf\udce9.")  # \udce9 reaches the script as the one byte E9
        self.sh("drop", self.folder, "s01", "--why", "d\udce9j\udce0 vu")
        self.assertEqual([r["id"] for r in self.rows()], ["s01", "s02", "s03"])
        self.assertEqual((self.rows()[0]["dropped"], self.rows()[2]["says"]), ("d\ufffdj\ufffd vu", "It is retried 5 times, says the caf\ufffd."))

    def test_check_without_a_ledger_is_an_error(self):
        self.assertEqual(self.sh("check", self.work / "empty")[0], 1)


class Pictures(Case):
    """A screenshot is saved as a source, with where and when it was taken."""

    def setUp(self):
        super().setUp()
        self.shot = self.work / "shot.png"
        self.shot.write_bytes(b"\x89PNG\r\n\x1a\n" + b"dashboard at 14:05")

    def snap(self, name="errors-1405", origin="the errors dashboard on staging, 2026-11-28 14:05", image=None):
        args = ["snap", self.folder, name, "--image", image or self.shot]
        return self.sh(*args, *(["--origin", origin] if origin else []))

    def test_a_picture_is_copied_with_its_origin_and_a_fingerprint(self):
        code, out = self.snap()
        self.assertEqual(code, 0, out)
        saved = self.folder / "snapshots" / "errors-1405.png"
        self.assertEqual(saved.read_bytes(), self.shot.read_bytes())
        entry = json.loads((self.folder / "snapshots" / "index.json").read_text())["errors-1405.png"]
        self.assertEqual(entry["origin"], "the errors dashboard on staging, 2026-11-28 14:05")
        self.assertEqual(len(entry["sha256"]), 64)
        self.assertIn("snapshots/errors-1405.png", out)

    def test_the_line_for_the_text_gives_a_path_that_is_there_and_says_from_where(self):
        for folder, beside, link in [("sources/job", self.work, "sources/job/snapshots/shot-1.png"),
                                     (self.work / "docs" / "sources" / "job", self.work / "docs", "sources/job/snapshots/shot-1.png"),
                                     ("out/evidence", self.work / "out", "evidence/snapshots/shot-1.png"),
                                     ("evidence", self.work, "evidence/snapshots/shot-1.png")]:
            with self.subTest(folder=folder):
                code, out = self.sh("snap", folder, "shot-1", "--image", self.shot, "--origin", "staging, 14:05")
                self.assertEqual(code, 0, out)
                self.assertIn(f"![what it shows]({link})", out)
                self.assertTrue((beside / link).is_file())
                self.assertIn(f"a text in {beside}", out)

    def test_a_picture_without_an_origin_is_refused(self):
        code, out = self.snap(origin=None)
        self.assertEqual(code, 1, out)
        self.assertIn("--origin", out)
        self.assertFalse((self.folder / "snapshots" / "errors-1405.png").exists())

    def test_a_file_that_is_no_picture_is_refused(self):
        code, out = self.snap(image=self.work / "config.py")
        self.assertEqual(code, 1, out)
        self.assertIn("png", out)

    def test_a_saved_picture_is_not_overwritten_by_another(self):
        self.snap()
        other = self.work / "other.png"
        other.write_bytes(b"\x89PNG another screen")
        code, out = self.snap(image=other)
        self.assertEqual(code, 1, out)
        self.assertIn("pick another name", out)

    def test_a_picture_that_already_lies_in_snapshots_gets_its_origin(self):
        there = self.folder / "snapshots" / "errors-1405.png"
        there.parent.mkdir(parents=True)
        there.write_bytes(self.shot.read_bytes())
        code, out = self.snap(image=there)
        self.assertEqual(code, 0, out)
        self.assertEqual(there.read_bytes(), self.shot.read_bytes())
        self.assertIn("errors-1405.png", json.loads((there.parent / "index.json").read_text()))

    def test_list_shows_the_pictures(self):
        self.snap()
        code, out = self.sh("list", self.folder)
        self.assertEqual(code, 0, out)
        self.assertIn("picture  snapshots/errors-1405.png  the errors dashboard on staging, 2026-11-28 14:05", out)
        self.assertTrue(out.strip().endswith("1 picture."), out)

    def test_check_passes_a_folder_of_pictures_and_catches_a_changed_one(self):
        self.snap()
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 0, out)
        self.assertIn("OK: nothing to fix. Checked: 0 rows, 1 picture.", out)
        (self.folder / "snapshots" / "errors-1405.png").write_bytes(b"edited")
        code, out = self.sh("check", self.folder)
        self.assertEqual(code, 1, out)
        self.assertIn("errors-1405.png: the picture changed since it was saved", out)


if __name__ == "__main__":
    unittest.main()


class Pointers(Case):
    """A fact that a kept row holds, stated in the text, carries a pointer to the row's source."""

    PAGE = "Plans\nThe Team plan costs $49 a month for 10 seats.\nSupport answers within 24 hours.\n"

    def setUp(self):
        super().setUp()
        self.add("MAX_RETRIES = 5", "A failed charge is retried 5 times.")
        self.sh("snap", self.folder, "pricing", "--origin", "https://example.com/pricing, read 2026-12-05", "--text", self.PAGE)
        self.sh("add", self.folder, "--source", self.folder / "snapshots" / "pricing.txt",
                "--quote", "$49 a month for 10 seats", "--says", "The Team plan costs $49 a month for 10 seats.")
        self.text = self.work / "report.md"

    def check(self, text):
        self.text.write_text(text)
        return self.sh("pointers", self.folder, self.text)

    def test_a_fact_from_a_page_without_its_link_is_a_warning_that_gives_the_link(self):
        code, out = self.check("# Costs\n\nThe Team plan costs $49 a month for 10 seats.\n")
        self.assertEqual(code, 0)
        self.assertIn("WARN no-pointer", out)
        self.assertIn("s02", out)
        self.assertIn("https://example.com/pricing", out)
        self.assertIn("1 warning", out.strip().split("\n")[-1])

    def test_the_link_in_the_same_section_clears_it(self):
        code, out = self.check("# Costs\n\nThe Team plan costs $49 a month for 10 seats ([pricing](https://example.com/pricing)).\n")
        self.assertNotIn("WARN", out)
        self.assertTrue(out.strip().split("\n")[-1].startswith("OK: "), out)

    def test_a_link_in_another_section_does_not_count(self):
        code, out = self.check("# Costs\n\nThe Team plan costs $49 a month for 10 seats.\n\n# Links\n\nhttps://example.com/pricing\n")
        self.assertIn("WARN no-pointer", out)

    def test_a_fact_from_a_file_is_pointed_at_by_the_file_name(self):
        code, out = self.check("# Retries\n\nA failed charge is retried 5 times.\n")
        self.assertIn("s01", out)
        self.assertIn("config.py", out)
        code, out = self.check("# Retries\n\nA failed charge is retried 5 times (`config.py:2`).\n")
        self.assertNotIn("WARN", out)

    def test_a_row_the_text_does_not_state_is_not_listed(self):
        code, out = self.check("# Teams\n\nWe have 5 teams and 49 open tickets, 10 of them old.\n")
        self.assertNotIn("WARN", out)

    def test_a_source_with_no_address_asks_for_no_pointer(self):
        self.sh("snap", self.folder, "lead", "--origin", "the user, in this chat", "--text", "We cannot ship after the 14th of March.")
        self.sh("add", self.folder, "--source", self.folder / "snapshots" / "lead.txt", "--quote", "cannot ship after the 14th", "--says", "The lead cannot ship after the 14th.")
        code, out = self.check("# Dates\n\nThe lead cannot ship after the 14th.\n")
        self.assertNotIn("WARN", out)
        self.assertIn("1 with no address", out)

    def test_a_dropped_row_is_not_listed(self):
        self.sh("drop", self.folder, "s02", "--why", "the price changed")
        code, out = self.check("# Costs\n\nThe Team plan costs $49 a month for 10 seats.\n")
        self.assertNotIn("WARN", out)

    def test_a_text_without_headings_is_one_section(self):
        code, out = self.check("The Team plan costs $49 a month for 10 seats.\n\nSee https://example.com/pricing for the rest.\n")
        self.assertNotIn("WARN", out)
