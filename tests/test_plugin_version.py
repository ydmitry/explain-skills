"""The plugin has a version, and a change to what it ships comes with a new one.

Claude Code keeps an installed plugin on its cached copy until the version in plugin.json changes. So a change to
the skills that leaves the version alone never reaches the people who installed the plugin, and nothing tells them.
"""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ".claude-plugin/plugin.json"
SHIPPED = ("skills", "hooks", "output-styles", "commands", "agents")


def git(repo: Path, *args) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if done.returncode not in (0, 1):
        raise RuntimeError(done.stderr.strip())
    return done.stdout


def version(repo: Path):
    return json.loads((repo / MANIFEST).read_text()).get("version")


def changed_since_the_version(repo: Path) -> list:
    """Shipped files that differ from the commit which gave plugin.json its present version."""
    now = version(repo)
    since = None
    for commit in git(repo, "log", "--format=%H", "--", MANIFEST).split():
        try:
            then = json.loads(git(repo, "show", f"{commit}:{MANIFEST}")).get("version")
        except (RuntimeError, ValueError):
            then = None
        if then != now:
            break
        since = commit
    if since is None:
        return []  # the version is new in the working tree, or the manifest has no history here
    here = [p for p in SHIPPED if (repo / p).exists()]
    return git(repo, "diff", "--name-only", since, "--", *here).split()


class Manifest(unittest.TestCase):
    def test_the_plugin_has_a_version_of_three_numbers(self):
        self.assertRegex(version(ROOT) or "", r"^\d+\.\d+\.\d+$")

    def test_what_ships_did_not_change_under_the_same_version(self):
        if not (ROOT / ".git").exists():
            self.skipTest("not a git checkout")
        changed = changed_since_the_version(ROOT)
        self.assertEqual(changed, [], f"raise \"version\" in {MANIFEST}: these changed under {version(ROOT)}")


class TheRule(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-q")
        self.write(MANIFEST, '{"name": "x", "version": "1.0.0"}')
        self.write("skills/a/SKILL.md", "one")
        self.commit()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path: str, text: str):
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def commit(self):
        git(self.repo, "add", ".")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit",
            "-q", "-m", "c")

    def bump(self, to: str):
        text = (self.repo / MANIFEST).read_text()
        self.write(MANIFEST, re.sub(r"\d+\.\d+\.\d+", to, text))

    def test_nothing_changed(self):
        self.assertEqual(changed_since_the_version(self.repo), [])

    def test_a_committed_skill_change_under_the_same_version_is_listed(self):
        self.write("skills/a/SKILL.md", "two")
        self.commit()
        self.assertEqual(changed_since_the_version(self.repo), ["skills/a/SKILL.md"])

    def test_an_uncommitted_skill_change_is_listed(self):
        self.write("skills/a/SKILL.md", "two")
        self.assertEqual(changed_since_the_version(self.repo), ["skills/a/SKILL.md"])

    def test_a_change_with_a_new_version_in_the_same_commit_passes(self):
        self.write("skills/a/SKILL.md", "two")
        self.bump("1.0.1")
        self.commit()
        self.assertEqual(changed_since_the_version(self.repo), [])

    def test_a_new_version_not_yet_committed_passes(self):
        self.write("skills/a/SKILL.md", "two")
        self.commit()
        self.bump("1.0.1")
        self.assertEqual(changed_since_the_version(self.repo), [])

    def test_another_edit_of_the_manifest_does_not_reset_the_count(self):
        self.write("skills/a/SKILL.md", "two")
        self.commit()
        self.write(MANIFEST, '{"name": "x", "version": "1.0.0", "license": "MIT"}')
        self.commit()
        self.assertEqual(changed_since_the_version(self.repo), ["skills/a/SKILL.md"])

    def test_a_file_outside_what_ships_is_not_counted(self):
        self.write("README.md", "new")
        self.write("tests/test_x.py", "new")
        self.commit()
        self.assertEqual(changed_since_the_version(self.repo), [])


if __name__ == "__main__":
    unittest.main()
