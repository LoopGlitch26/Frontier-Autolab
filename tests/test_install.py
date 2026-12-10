"""Installing Autolab (setup.cfg, `pip install .`): its data lives outside Python's packages, and every file it loads at
run time ships in the package."""
import configparser
import fnmatch
import os
import pathlib
import re
import subprocess
import tempfile
import unittest
from unittest import mock

from autolab import store

ROOT = pathlib.Path(__file__).resolve().parent.parent


class DataHomeTests(unittest.TestCase):
    def test_autolab_home_wins(self):
        with mock.patch.dict(os.environ, {"AUTOLAB_HOME": "/tmp/lab-home"}):
            self.assertEqual(store.data_home(), pathlib.Path("/tmp/lab-home"))

    def test_a_checkout_keeps_its_data_beside_the_code(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AUTOLAB_HOME", None)
            self.assertEqual(store.data_home(), ROOT / ".autolab")  # this repository is a checkout

    def test_an_installed_copy_keeps_its_data_in_the_home_folder(self):
        with mock.patch.object(store, "ROOT", pathlib.Path("/opt/site-packages")), mock.patch.dict(os.environ, {}):
            os.environ.pop("AUTOLAB_HOME", None)
            self.assertEqual(store.data_home(), pathlib.Path.home() / ".autolab")


class PackageDataTests(unittest.TestCase):
    def test_every_file_the_app_loads_ships_in_the_package(self):
        """A page file, a skill or a template left out of setup.cfg would work in a checkout and break once
        installed; this lists every non-Python file under autolab/ against the patterns."""
        cfg = configparser.ConfigParser()
        cfg.read(ROOT / "setup.cfg")
        patterns = [p.strip() for p in cfg["options.package_data"]["autolab"].splitlines() if p.strip()]
        pkg = ROOT / "autolab"
        missing = [str(f.relative_to(pkg)) for f in pkg.rglob("*")
                   if f.is_file() and f.suffix != ".py" and "__pycache__" not in f.parts
                   and not any(fnmatch.fnmatch(str(f.relative_to(pkg)), p) and
                               str(f.relative_to(pkg)).count("/") == p.count("/") for p in patterns)]
        # Python files under templates/ are data too (the sample product)
        missing += [str(f.relative_to(pkg)) for f in (pkg / "templates").rglob("*.py")
                    if not any(fnmatch.fnmatch(str(f.relative_to(pkg)), p) and
                               str(f.relative_to(pkg)).count("/") == p.count("/") for p in patterns)]
        self.assertEqual(missing, [])

    def test_the_command_and_only_the_app_are_declared(self):
        """Only `autolab` ships: a generic top-level `harness` installed beside it could clash with another package of
        that name, and the pilot's harness doesn't run outside a checkout."""
        cfg = configparser.ConfigParser()
        cfg.read(ROOT / "setup.cfg")
        self.assertIn("autolab = autolab.__main__:main", cfg["options.entry_points"]["console_scripts"])
        self.assertEqual([p.strip() for p in cfg["options"]["packages"].split(",")], ["autolab"])

    def test_the_app_imports_nothing_from_the_paper_harness(self):
        """harness/ isn't installed, so an import of it from the app works in a checkout and breaks once installed."""
        offenders = [str(f.relative_to(ROOT)) for f in (ROOT / "autolab").rglob("*.py")
                     if "templates" not in f.parts
                     and any(line.lstrip().startswith(("import harness", "from harness"))
                             for line in f.read_text().splitlines())]
        self.assertEqual(offenders, [])


class ReleaseTagTests(unittest.TestCase):
    """docs/releasing.md's tag command, run with stand-ins for gh and git that answer only the exact questions it
    should ask. On 12-10 main already named 0.2.0 before the release merged, so a check of main's version alone would
    have tagged the commit before the release."""
    MERGE = "f6530cc2c88d1f2933f1fdaca4d41182dacd0333"

    def tag(self, merged=True, on_main=True, sets_version=True, parent_has_version=False):
        line = next(l.strip() for l in (ROOT / "docs" / "releasing.md").read_text().splitlines()
                    if "git tag" in l and "git push" in l)
        version = re.search(r"\bV=([^;\s]+);", line).group(1)
        other = version + ".9"
        with tempfile.TemporaryDirectory() as d:
            calls = pathlib.Path(d, "calls")
            git = "\n".join([
                f'echo "$*" >> "{calls}"',
                'case "$*" in',
                f'  "show {self.MERGE}:setup.cfg") printf "[metadata]\\nversion = {version if sets_version else other}\\n" ;;',
                f'  "show {self.MERGE}^1:setup.cfg") printf "[metadata]\\nversion = {version if parent_has_version else other}\\n" ;;',
                f'  "merge-base --is-ancestor {self.MERGE} origin/main") {"true" if on_main else "false"} ;;',
                '  "fetch origin"|tag*|push*) true ;;',
                '  *) exit 1 ;;',
                'esac'])
            stubs = {"gh": f'echo "{self.MERGE if merged else ""}"', "git": git}
            for name, body in stubs.items():
                pathlib.Path(d, name).write_text("#!/bin/sh\n" + body + "\n")
                pathlib.Path(d, name).chmod(0o755)
            out = subprocess.run(["/bin/sh", "-c", line], env={"PATH": f"{d}:/usr/bin:/bin"}, check=False,
                                 capture_output=True, text=True).stdout
            made = calls.read_text().splitlines() if calls.exists() else []
        return version, [c for c in made if c.startswith(("tag", "push"))], out

    def test_the_merge_commit_is_tagged_and_pushed(self):
        version, made, out = self.tag()
        self.assertEqual(made, [f"tag v{version} {self.MERGE}", f"push origin v{version}"])
        self.assertEqual(out, "")

    def test_nothing_is_tagged_before_the_release_is_merged(self):
        _, made, out = self.tag(merged=False)
        self.assertEqual(made, [])
        self.assertIn("No tag pushed", out)

    def test_a_merge_commit_not_on_main_is_not_tagged(self):
        self.assertEqual(self.tag(on_main=False)[1], [])

    def test_a_merge_commit_with_another_version_is_not_tagged(self):
        self.assertEqual(self.tag(sets_version=False)[1], [])

    def test_an_earlier_pull_request_with_the_same_version_is_not_tagged(self):
        """A wrong P: its merge commit is on main and names the version, but didn't set it."""
        self.assertEqual(self.tag(parent_has_version=True)[1], [])


if __name__ == "__main__":
    unittest.main()
