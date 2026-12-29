#!/usr/bin/env python3
"""The checks of steps 1 to 3 of explain-well in one command: python3 explain_check.py TEXT [--sources FOLDER] [--after-read]

Runs, on the text as it stands: the form check of skimmable-writing, the scan of deslop-prose, its comparison with
the copy from before the sentence pass (when `prose_check.py start` made one), and, with --sources, the check of a
keep-sources folder and whether each stated fact points at its source (a warning, never a failure), and what backs
each section: its links, quotes, figures and pictures (`evidence.py`, warnings too). Prints what each one lists, then
one line for each check, then a last line that starts OK or FIX and names the checks that still list something.
Exit 0 when none does.

--after-read leaves the comparison with the copy out: a fix for a reader adds what the sentence pass may not. It
warns of a page, or of slides, beside the text that were made before the text's last change.
"""
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
def run(script: str, *args) -> tuple:
    done = subprocess.run([sys.executable, str(SKILLS / script), *map(str, args)], capture_output=True, text=True)
    return done.returncode, (done.stdout + done.stderr).strip()


def main() -> int:
    args = sys.argv[1:]
    after = "--after-read" in args
    sources = args[args.index("--sources") + 1] if "--sources" in args else None
    files = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] != "--sources")]
    if len(files) != 1:
        print(__doc__)
        return 2
    text = Path(files[0])
    lines, failed, ran = [], [], []

    def step(name, code, out, show=True):
        ran.append(name)
        if code:
            failed.append(name)
        if show and out and (code or name == "tells"):
            print(f"--- {name}\n{out}")
        lines.append(f"{name}: {'something to fix, listed above' if code else 'nothing to fix'}")

    step("form", *run("skimmable-writing/scripts/skim_check.py", text))
    code, out = run("deslop-prose/scripts/prose_check.py", "scan", text)
    print(f"--- tells (a listed line may be fine)\n{out}")
    if after:
        lines.append("sentences: not checked after a read")
    else:
        code, out = run("deslop-prose/scripts/prose_check.py", "check", text)
        if out.startswith("no copy from before the rewrite"):  # its first words only: the errors below them quote the text
            lines.append("sentences: not checked, no copy from before the sentence pass")
        else:
            step("sentences", code, out)
    warned = 0
    if sources:
        step("sources", *run("keep-sources/scripts/sources.py", "check", sources))
        _, out = run("keep-sources/scripts/sources.py", "pointers", sources, text)
        listed = [l for l in out.splitlines() if l.startswith("WARN")]
        warned = len(listed)
        if listed:
            print("--- pointers\n" + "\n".join(listed))
        ran.append("pointers")
        lines.append(f"pointers: {warned} fact{'s' if warned != 1 else ''} with no pointer to its source, listed above" if warned
                     else "pointers: every stated fact points at its source")
    for page in (text.with_suffix(".html"), text.with_name("slides.html")) if after else ():
        if page.is_file() and page.stat().st_mtime < text.stat().st_mtime:
            print(f"--- pages\nWARN older-than-the-text {page.name} was made before the text's last change and does not show it. Correct "
                  "its figures and slides, then make and check it again.")
            lines.append(f"{page.name}: older than the text, listed above")
            warned += 1
    _, out = run("explain-well/scripts/evidence.py", text)
    listed = [l for l in out.splitlines() if l.startswith("WARN")]
    table = [l for l in out.splitlines() if not l.startswith(("WARN", "OK", "FIX", "In the text:"))]
    counts = [l for l in out.splitlines() if l.startswith("In the text:")]
    print("--- what backs each section\n" + "\n".join(table + listed + counts))
    warned += len(listed)
    ran.append("sections")
    lines.append(f"sections: {len(listed)} warning{'s' if len(listed) != 1 else ''}, listed above" if listed
                 else "sections: each one that states a fact links to its source and quotes it")
    print("\n".join(lines))
    checked = ", ".join(ran) + ("" if sources else "; no sources folder given")
    warn = f", {warned} warning{'s' if warned != 1 else ''}" if warned else ""
    print(f"FIX: {', '.join(failed)}{warn}. Checked: {checked}." if failed else f"OK: nothing to fix{warn}. Checked: {checked}.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
