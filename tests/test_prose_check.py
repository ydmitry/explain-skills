import tempfile
import unittest
from pathlib import Path

from util import run

P = "deslop-prose/scripts/prose_check.py"
BEFORE = """# Retry policy

Great question! Let's dive in. The retry limit plays a key role in billing: a failed charge is retried 5 times.

## Limits

- **Timeout:** each try waits 600 seconds, which is a testament to our commitment.
- **Backoff:** it's not just a delay, it's a strategy.

| Setting | Value |
|---|---|
| `MAX_RETRIES` | 5 |

See https://example.com/retries for the full list.

```
retry --limit 5  # we delve into this later
```

> A quoted line that says we delve into things.
"""
AFTER = """# Retry policy

A failed charge is retried 5 times.

## Limits

- **Timeout:** each try waits 600 seconds.
- **Backoff:** the delay doubles after each try.

| Setting | Value |
|---|---|
| `MAX_RETRIES` | 5 |

See https://example.com/retries for the full list.

```
retry --limit 5  # we delve into this later
```

> A quoted line that says we delve into things.
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name).resolve()
        self.file = self.work / "text.md"
        self.file.write_text(BEFORE)
        self.assertEqual(self.sh("start", self.file)[0], 0)

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, *args):
        return run(P, *args, cwd=self.work)

    def check(self, after: str, *more):
        self.file.write_text(after)
        return self.sh("check", self.file, *more)

    def check_pair(self, before: str, after: str):
        other = self.work / "before.md"
        other.write_text(before)
        self.file.write_text(after)
        return self.sh("check", self.file, "--before", other)


class Scan(Case):
    def test_known_tells_are_listed_with_their_line(self):
        code, out = self.sh("scan", self.file)
        self.assertEqual(code, 0, out)
        for tell in ("great question", "let's dive", "plays a key role", "testament", "it's not just a delay, it's"):
            self.assertIn(tell, out.lower())
        self.assertIn("LINE 3 [chat leftover]", out)
        self.assertIn("LINE 8 [not X but Y]", out)

    def test_code_quotes_and_headings_are_not_scanned(self):
        code, out = self.sh("scan", self.file)
        self.assertNotIn("delve", out.lower())

    def test_a_clean_text_has_nothing_listed(self):
        self.file.write_text(AFTER)
        code, out = self.sh("scan", self.file)
        self.assertIn("Found 0 known tells in 0 lines, and 0 dashes", out)
        self.assertNotRegex(out, r"\b[a-z_]+=\d")

    def test_dashes_are_counted(self):
        self.file.write_text("The fix — shipped Tuesday — works. It was late -- very late.\n")
        self.assertIn("and 3 dashes (", self.sh("scan", self.file)[1])


class Check(Case):
    def test_a_rewrite_inside_the_limits_passes(self):
        code, out = self.check(AFTER)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().split("\n")[-1], "OK: nothing to fix. Checked: the rewrite against the copy from before it.")
        self.assertIn("NOTE words:", out)

    def test_an_unchanged_file_passes(self):
        self.assertEqual(self.check(BEFORE)[0], 0)

    def test_a_lost_number_is_an_error_unless_accepted(self):
        lost = AFTER.replace("each try waits 600 seconds", "each try waits a while")
        code, out = self.check(lost)
        self.assertEqual(code, 1)
        self.assertIn("number lost: 600", out)
        code, out = self.check(lost, "--gone", "600")
        self.assertEqual(code, 0, out)
        self.assertIn("accepted by --gone", out)

    def test_an_added_number_is_an_error(self):
        code, out = self.check(AFTER.replace("retried 5 times", "retried 5 times within 30 days"))
        self.assertEqual(code, 1)
        self.assertIn("number added: 30", out)

    def test_headings_stay_as_they_are(self):
        code, out = self.check(AFTER.replace("## Limits", "## The limits that matter"))
        self.assertEqual(code, 1)
        self.assertIn("heading changed or removed: ## Limits", out)

    def test_lists_tables_and_bold_keep_their_count(self):
        code, out = self.check(AFTER.replace("- **Backoff:** the delay doubles after each try.\n", ""))
        self.assertEqual(code, 1)
        self.assertIn("2 list items before, 1 after", out)
        code, out = self.check(AFTER.replace("**Timeout:**", "Timeout:"))
        self.assertIn("2 things in bold before, 1 after", out)
        code, out = self.check(AFTER.replace("| `MAX_RETRIES` | 5 |\n", ""))
        self.assertIn("table rows before", out)

    def test_code_names_links_and_code_blocks_are_kept(self):
        code, out = self.check(AFTER.replace("`MAX_RETRIES`", "the limit"))
        self.assertIn("code name lost: MAX_RETRIES", out)
        code, out = self.check(AFTER.replace("https://example.com/retries", "the docs"))
        self.assertIn("link lost: https://example.com/retries", out)
        code, out = self.check(AFTER.replace("retry --limit 5  # we delve into this later", "retry --limit 5"))
        self.assertIn("a code block changed", out)

    def test_a_numbered_list_does_not_hide_a_lost_or_added_number(self):
        steps = "\n1. Build the image.\n2. Push it.\n3. Roll it out.\n"
        code, out = self.check_pair("# Deploy\n\nThe job runs on 3 hosts.\n" + steps,
                                    "# Deploy\n\nThe job runs on every host, 2 at a time.\n" + steps)
        self.assertEqual(code, 1, out)
        self.assertIn("number lost: 3", out)
        self.assertIn("number added: 2", out)

    def test_renumbering_a_numbered_list_adds_no_number(self):
        code, out = self.check_pair("# Steps\n\n1. Build the image.\n1. Push it.\n1. Roll it out.\n",
                                    "# Steps\n\n1. Build the image.\n2. Push it.\n3. Roll it out.\n")
        self.assertEqual(code, 0, out)
        self.assertIn("OK: nothing to fix.", out)

    def test_a_dropped_relative_or_anchor_link_is_an_error(self):
        code, out = self.check_pair("# Setup\n\nRead [the install guide](docs/install.md) first, then [the limits](#limits).\n",
                                    "# Setup\n\nRead the install guide first, then the limits.\n")
        self.assertEqual(code, 1, out)
        self.assertIn("link lost: docs/install.md", out)
        self.assertIn("link lost: #limits", out)

    def test_swapped_link_addresses_are_an_error(self):
        code, out = self.check_pair(
            "# Setup\n\nThe [API docs](https://example.com/api) and the [status page](https://example.com/status) are public.\n",
            "# Setup\n\nThe [API docs](https://example.com/status) and the [status page](https://example.com/api) are public.\n")
        self.assertEqual(code, 1, out)
        self.assertIn("[API docs]", out)
        self.assertIn("[status page]", out)

    def test_rewording_the_words_of_a_link_keeps_the_link(self):
        code, out = self.check_pair("# Setup\n\nRead [the install guide](docs/install.md) before you start.\n",
                                    "# Setup\n\nRead [the guide](docs/install.md) first.\n")
        self.assertEqual(code, 0, out)

    def test_an_added_pointer_to_a_source_is_a_note_and_fails_nothing(self):
        for pointer in ("([retry.py](src/retry.py#L12))", "([`retry.py:12`](src/retry.py#L12))", "([retry.py, line 12](src/retry.py#L12))",
                        "(`src/retry.py:12`)", "(`src/retry.py:12-14`)", "(`src/retry.py`)", "(https://example.com/pull/212)"):
            code, out = self.check(AFTER.replace("retried 5 times.", f"retried 5 times {pointer}."))
            self.assertEqual(code, 0, pointer + "\n" + out)
            self.assertRegex(out, r"NOTE (link|code name) added: \S+ \(it points at a source", pointer)
        code, out = self.check(AFTER.replace("## Limits", "![Five tries](figures/text/fig-1.svg)\n\n## Limits"))
        self.assertEqual(code, 0, out)

    def test_a_pointer_brings_no_fact_in_and_hides_no_loss(self):
        for change, says in ((("retried 5 times.", "retried [7 times](src/retry.py#L12)."), "number added: 7"),
                             (("retried 5 times.", "retried 5 times by [`Retrier`](src/retry.py#L12)."), "code name added: Retrier"),
                             (("retried 5 times.", "retried 5 times by `group.pid`."), "code name added: group.pid"),
                             (("waits 600 seconds.", "waits ([retry.py](src/retry.py#L12))."), "number lost: 600"),
                             (("https://example.com/retries", "https://example.com/tries"), "link lost: https://example.com/retries")):
            code, out = self.check(AFTER.replace(*change))
            self.assertEqual(code, 1, out)
            self.assertIn("ERROR " + says, out)

    def test_a_pointer_that_changed_is_no_added_one(self):
        before = "# Setup\n\nThe [API docs](api.md) and [the log, line 3](run.log) are public. See [the guide](api.md), `src/api.py:12` and `src/api.py:12` again. It takes 3 steps.\n"
        for old, new, says in (("[API docs](api.md)", "[API docs](https://example.com/api)", "link added: https://example.com/api"),
                               ("`src/api.py:12` again", "`src/api.py:99` again", "code name added: src/api.py:99"),
                               ("line 3]", "line 99]", "number added: 99")):
            code, out = self.check_pair(before, before.replace(old, new))
            self.assertEqual(code, 1, out)
            self.assertIn("ERROR " + says, out)

    def test_before_names_another_copy(self):
        other = self.work / "other.md"
        other.write_text(AFTER)
        self.file.write_text(AFTER)
        self.assertEqual(self.sh("check", self.file, "--before", other)[0], 0)

    def test_check_without_a_copy_says_what_to_do(self):
        fresh = self.work / "fresh.md"
        fresh.write_text(AFTER)
        code, out = self.sh("check", fresh)
        self.assertEqual(code, 1)
        self.assertIn("run `start FILE` first", out)


if __name__ == "__main__":
    unittest.main()
