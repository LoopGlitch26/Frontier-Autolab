"""Installing Autolab (setup.cfg, `pip install .`): its data lives outside Python's packages, and every file it loads at
run time ships in the package."""
import configparser
import fnmatch
import os
import pathlib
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


if __name__ == "__main__":
    unittest.main()
