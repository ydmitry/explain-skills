import importlib.util
import re
import struct
import tempfile
import unittest
from pathlib import Path

from util import run

P = "render-presentation/scripts/present.py"
C = "render-presentation/scripts/presentation_check.py"
CLAIM = "Before the guard 3 of 8 checks passed, after it all 8 pass."
FIG = f'''<svg xmlns="http://www.w3.org/2000/svg" id="fig-1" viewBox="0 0 320 120" role="img"
     aria-label="{CLAIM}">
  <defs><style>
    #fig-1 .lbl {{ font-size: 12px; }}
  </style></defs>
  <rect x="24" y="40" width="42" height="20" rx="4" style="fill:var(--error)"/>
  <text class="lbl" x="24" y="84">3 of 8 pass</text>
  <rect x="184" y="40" width="112" height="20" rx="4" style="fill:var(--ok)"/>
  <text class="lbl" x="184" y="84">all 8 pass</text>
</svg>
'''
SLIDES = f"""# The guard and the checks

One run, one machine.

## The guard made every check pass

Figure: {CLAIM}

Takeaway: A bad header **never** registers.
Key: yes
Notes: One run on one machine showed it.

## The guard now runs first

1. Parse the header.
2. Run the guard.

| Check | Before | After |
|---|---|---|
| name | fail | pass |

Takeaway: The order is the fix.

## What one run does not show

It was one machine. See `run.log`.

Takeaway: Run it on a second machine.
Key: yes
"""
HAS_BROWSER = importlib.util.find_spec("playwright") is not None


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "figures" / "slides").mkdir(parents=True)
        (self.dir / "figures" / "slides" / "fig-1.svg").write_text(FIG)
        (self.dir / "slides.md").write_text(SLIDES)

    def tearDown(self):
        self.tmp.cleanup()

    def present(self, *args):
        return run(P, "slides.md", *args, cwd=self.dir)

    def check(self, *args):
        return run(C, "slides.html", "slides.md", *args, cwd=self.dir)

    def page(self):
        return (self.dir / "slides.html").read_text()


class Present(Folder):
    def test_it_writes_one_page_and_counts_the_slides(self):
        code, out = self.present()
        self.assertEqual(code, 0, out)
        self.assertIn("slides.html", out)
        self.assertIn("Page written: 3 slides (2 key), 1 figure.", out)

    def test_each_slide_is_a_section_with_its_number_title_and_takeaway(self):
        self.present()
        page = self.page()
        self.assertEqual(len(re.findall(r'<section class="slide[^"]*" id="slide-\d+"', page)), 4)  # the title slide and three
        self.assertIn("2 / 3", page)
        self.assertIn("<h2>The guard now runs first</h2>", page)
        self.assertIn('<p class="takeaway">A bad header <strong>never</strong> registers.</p>', page)

    def test_the_title_slide_holds_the_title_and_the_lines_under_it(self):
        self.present()
        cover = re.search(r'<section class="slide cover" id="slide-0">(.*?)</section>', self.page(), re.S).group(1)
        self.assertIn("<h1>The guard and the checks</h1>", cover)
        self.assertIn("One run, one machine.", cover)

    def test_the_figure_is_inline_and_its_sentence_is_not_printed_as_a_caption(self):
        self.present()
        page = self.page()
        self.assertIn('<svg xmlns="http://www.w3.org/2000/svg" id="fig-1"', page)
        self.assertNotIn("<figcaption>", page)
        self.assertEqual(page.count(CLAIM), 1)            # only as the figure's accessible name

    def test_the_notes_are_in_the_page_and_the_key_line_is_not(self):
        self.present()
        page = self.page()
        self.assertIn('<aside class="notes">One run on one machine showed it.</aside>', page)
        self.assertNotIn("Key:", page)
        self.assertNotIn("Takeaway:", page)

    def slide(self, slides, n):
        """What present.py makes of slide n of these slides, once the check has found the page and the slides to agree."""
        (self.dir / "slides.md").write_text(slides)
        self.assertEqual(self.present()[0], 0)
        code, out = self.check("--no-measure")
        self.assertEqual(code, 0, out)
        return re.search(rf'id="slide-{n}">(.*?)</section>', self.page(), re.S).group(1)

    def test_a_takeaway_and_notes_run_over_their_second_line(self):
        made = self.slide(SLIDES.replace("**never** registers.\n", "**never\nregisters** here.\n").replace("machine showed it.\n", "machine\nshowed it.\n"), 1)
        self.assertIn('<p class="takeaway">A bad header <strong>never registers</strong> here.</p>', made)
        self.assertIn('<aside class="notes">One run on one machine showed it.</aside>', made)
        self.assertEqual((made.count("registers"), made.count("showed it")), (1, 1))

    def test_a_list_right_under_the_notes_is_for_the_speaker_too(self):
        made = self.slide(SLIDES.replace("Notes: One run on one machine showed it.\n", "Notes: Say first:\n1. one run\n2. one\n   machine\n\nA line of the slide.\n"), 1)
        notes = re.search(r'<aside class="notes">(.*?)</aside>', made, re.S).group(1)
        self.assertEqual(re.sub(r"\s*<[^>]+>\s*", "|", notes).strip("|"), "Say first:||one run||one machine")
        self.assertNotIn("A line of the slide", notes)
        made = self.slide(SLIDES.replace("Notes: One run on one machine showed it.\n", "Notes:\n1. one run\non one machine\n"), 1)
        self.assertRegex(made, r'<aside class="notes"><ol>\s*<li>one run on one machine</li>\s*</ol></aside>')

    def test_a_year_that_a_line_break_puts_first_opens_no_list(self):
        made = self.slide(SLIDES.replace("A bad header **never** registers.", "It ran on 28 November\n2026. All passed.").replace("One run on one machine showed it.", "It ran in\n2026. One run."), 1)
        self.assertIn('<p class="takeaway">It ran on 28 November 2026. All passed.</p>', made)
        self.assertIn('<aside class="notes">It ran in 2026. One run.</aside>', made)

    def test_a_list_a_table_and_a_figure_right_under_a_takeaway_stay_on_the_slide(self):
        for block, shown in (("- one run\n", "<li>one run</li>"), ("| Run |\n|---|\n| one |\n", "<td>one</td>"), (f"Figure: {CLAIM}\n", 'id="fig-1"')):
            slides = SLIDES.replace(f"Figure: {CLAIM}\n\n", "").replace("Takeaway: The order is the fix.\n", "Takeaway: The order is the fix.\n" + block)
            made = self.slide(slides, 2)
            self.assertIn('<p class="takeaway">The order is the fix.</p>', made)
            self.assertIn(shown, made)

    def test_a_line_that_starts_with_key_and_marks_nothing_is_a_line_of_the_slide(self):
        made = self.slide(SLIDES.replace("It was one machine.", "Key: P is passed."), 3)
        self.assertIn("Key: P is passed.", made)
        self.assertNotIn("Key:", self.slide(SLIDES.replace("Key: yes", "Key: No"), 1))

    def test_notes_under_the_decks_title_are_for_the_speaker(self):
        made = self.slide(SLIDES.replace("One run, one machine.\n", "One run, one machine.\n\nNotes: Say who ran it,\nand when.\n"), 0)
        self.assertIn('<aside class="notes">Say who ran it, and when.</aside>', made)
        self.assertNotIn("Notes:", made)
        self.assertIn("One run, one machine.", re.search(r'<div class="body">(.*?)</div>', made, re.S).group(1))

    def test_the_page_asks_the_network_for_nothing(self):
        self.present()
        self.assertIsNone(re.search(r'(?:src|href)="(?:https?:)?//', self.page()))

    def test_a_mark_with_no_figure_file_writes_no_page(self):
        (self.dir / "figures" / "slides" / "fig-1.svg").unlink()
        code, out = self.present()
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 7", out)
        self.assertFalse((self.dir / "slides.html").exists())

    def test_a_slide_with_no_takeaway_writes_no_page(self):
        (self.dir / "slides.md").write_text(SLIDES.replace("Takeaway: The order is the fix.\n", ""))
        code, out = self.present()
        self.assertEqual(code, 1)
        self.assertIn("ERROR line 13", out)
        self.assertIn("Takeaway", out)

    def test_a_file_with_no_slide_writes_no_page(self):
        (self.dir / "slides.md").write_text("# Only a title\n\nSome words.\n")
        code, out = self.present()
        self.assertEqual(code, 1)
        self.assertIn("no `## ` slide", out)

    def test_png_with_a_slide_that_is_not_there_is_refused(self):
        code, out = self.present("--png", "2,9")
        self.assertEqual(code, 1)
        self.assertIn("no slide 9", out)

    def test_png_key_with_no_key_slide_is_refused(self):
        (self.dir / "slides.md").write_text(SLIDES.replace("Key: yes\n", ""))
        code, out = self.present("--png", "key")
        self.assertEqual(code, 1)
        self.assertIn("no slide is marked", out)


class Check(Folder):
    def test_a_fresh_page_passes(self):
        self.present()
        code, out = self.check("--no-measure")
        self.assertEqual(code, 0, out)
        self.assertRegex(out.strip().split("\n")[-1], r"^OK: nothing to fix\. Checked: \d+ words, sizes not measured\.$")

    def test_an_edited_page_is_a_problem(self):
        self.present()
        (self.dir / "slides.html").write_text(self.page().replace("The order is the fix.", "The order is the cause."))
        code, out = self.check("--no-measure")
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM not-the-render", out)
        self.assertIn("PROBLEM words-differ", out)

    def test_slides_changed_after_the_render_are_a_problem(self):
        self.present()
        (self.dir / "slides.md").write_text(SLIDES.replace("It was one machine.", "It was one laptop."))
        code, out = self.check("--no-measure")
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM not-the-render", out)

    @unittest.skipUnless(HAS_BROWSER, "needs the playwright package")
    def test_measured_a_fitting_deck_passes(self):
        self.present()
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn(" words, sizes measured.", out)

    @unittest.skipUnless(HAS_BROWSER, "needs the playwright package")
    def test_measured_a_slide_too_full_for_its_frame_is_a_problem(self):
        rows = "".join(f"| check number {i} | fail | pass |\n" for i in range(40))
        (self.dir / "slides.md").write_text(SLIDES.replace("| name | fail | pass |\n", rows))
        self.present()
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("PROBLEM slide-overflow slide 2", out)


@unittest.skipUnless(HAS_BROWSER, "needs the playwright package")
class Cards(Folder):
    def size(self, path):
        data = path.read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        return struct.unpack(">II", data[16:24])

    def test_png_key_writes_a_picture_of_each_key_slide_at_slacks_size_doubled(self):
        code, out = self.present("--png", "key")
        self.assertEqual(code, 0, out)
        self.assertIn("2 of 2 cards made.", out)
        cards = sorted(p.name for p in (self.dir / "cards" / "slides").iterdir())
        self.assertEqual(cards, ["card-1.png", "card-3.png"])
        self.assertEqual(self.size(self.dir / "cards" / "slides" / "card-1.png"), (2732, 2000))

    def test_png_with_numbers_writes_those_slides(self):
        code, out = self.present("--png", "2")
        self.assertEqual(code, 0, out)
        self.assertEqual([p.name for p in (self.dir / "cards" / "slides").iterdir()], ["card-2.png"])

    def test_png_all_writes_every_slide_and_not_the_title_slide(self):
        code, out = self.present("--png", "all")
        self.assertEqual(code, 0, out)
        self.assertIn("3 of 3 cards made.", out)

    def test_a_class_name_of_a_figure_is_never_hidden_by_the_pages_own_rules(self):
        fig = FIG.replace('<rect x="24"', '<rect class="bar notes count" x="24"')
        (self.dir / "figures" / "slides" / "fig-1.svg").write_text(fig)
        self.present()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 1000})
            page.goto((self.dir / "slides.html").as_uri())
            page.evaluate("() => document.documentElement.setAttribute('data-card', '')")
            shown = page.evaluate("() => getComputedStyle(document.querySelector('#fig-1 rect.bar')).display")
            browser.close()
        self.assertNotEqual(shown, "none")

    def shown_on_a_card(self, selector):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 1000})
            page.goto((self.dir / "slides.html").as_uri())
            page.evaluate("() => document.documentElement.setAttribute('data-card', '')")
            shown = page.evaluate("s => getComputedStyle(document.querySelector(s)).display", selector)
            box = page.evaluate("() => { const r = document.querySelector('#slide-1 .fig').getBoundingClientRect(); return [r.top, r.bottom]; }")
            browser.close()
        return shown != "none", box

    def test_a_card_shows_no_slide_number(self):
        self.present()
        self.assertFalse(self.shown_on_a_card("#slide-1 .count")[0])

    def test_a_card_with_a_figure_gives_its_takeaways_room_to_the_figure(self):
        self.present()
        shown, (top, bottom) = self.shown_on_a_card("#slide-1 .takeaway")
        self.assertFalse(shown)
        self.assertGreater(bottom - top, 600)

    def test_a_card_with_no_figure_keeps_its_takeaway(self):
        self.present()
        self.assertTrue(self.shown_on_a_card("#slide-3 .takeaway")[0])

    def test_png_prints_the_takeaway_a_card_with_a_figure_left_out(self):
        code, out = self.present("--png", "key")
        self.assertEqual(code, 0, out)
        self.assertIn("card-1 takeaway: A bad header never registers.", out)
        self.assertNotIn("card-3 takeaway", out)

    def style_on_a_slide(self, script):
        self.present()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 1000})
            page.goto((self.dir / "slides.html").as_uri())
            got = page.evaluate(script)
            browser.close()
        return got

    def test_a_figure_stands_on_the_slide_with_no_box_around_it(self):
        got = self.style_on_a_slide("() => { const s = getComputedStyle(document.querySelector('#slide-1 .fig')); return [s.borderTopWidth, s.backgroundColor]; }")
        self.assertEqual(got, ["0px", "rgba(0, 0, 0, 0)"])

    def test_a_takeaway_is_a_plain_line_with_no_box(self):
        got = self.style_on_a_slide("() => { const s = getComputedStyle(document.querySelector('#slide-1 .takeaway')); return [s.borderTopWidth, s.backgroundColor]; }")
        self.assertEqual(got, ["0px", "rgba(0, 0, 0, 0)"])

    def test_the_slide_number_is_a_line_of_progress_on_the_bottom_edge(self):
        got = self.style_on_a_slide("""() => [1, 2, 3].map(n => { const s = document.querySelector('#slide-' + n);
            const c = s.querySelector('.count').getBoundingClientRect(), r = s.getBoundingClientRect();
            return [Math.round(c.width / r.width * 100), r.bottom - c.bottom <= 1, c.height < 12]; })""")
        self.assertEqual(got, [[33, True, True], [67, True, True], [100, True, True]])

    def test_a_slides_title_has_no_rule_under_it(self):
        got = self.style_on_a_slide("() => getComputedStyle(document.querySelector('#slide-1 h2'), '::after').content")
        self.assertEqual(got, "none")

    def test_the_takeaway_is_as_large_as_the_body(self):
        got = self.style_on_a_slide("() => parseFloat(getComputedStyle(document.querySelector('#slide-2 .takeaway')).fontSize) >= parseFloat(getComputedStyle(document.querySelector('#slide-2 .body')).fontSize)")
        self.assertTrue(got)

    def test_a_card_older_than_the_slides_is_a_warning(self):
        self.present("--png", "2")
        (self.dir / "slides.md").write_text(SLIDES.replace("It was one machine.", "It was one machine only."))
        self.present()
        code, out = self.check("--no-measure")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN card-stale", out)


if __name__ == "__main__":
    unittest.main()
