"""The security review of a lab's built product (autolab/security.py): each rule fires on its mistake, and ordinary
code, Autolab's own included, raises nothing."""
import pathlib
import tempfile
import unittest

from autolab import security

ROOT = pathlib.Path(__file__).resolve().parent.parent


class ScanTests(unittest.TestCase):
    def scan(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, text in files.items():
            path = pathlib.Path(tmp.name) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return security.scan(tmp.name)

    def test_each_rule_fires_on_its_mistake(self):
        cases = {
            "secret-key": ("app/keys.py", 'STRIPE = "sk_live_' + "a" * 24 + '"\n'),
            "sql-from-string": ("app/db.py", "cur.execute(f\"SELECT * FROM users WHERE name = '{name}'\")\n"),
            "shell-true": ("app/run.py", "import subprocess\nsubprocess.run(cmd, shell=True)\n"),
            "eval": ("app/calc.py", "value = eval(request.args['expr'])\n"),
            "unsafe-load": ("app/load.py", "import pickle\nobj = pickle.loads(blob)\n"),
            "tls-off": ("app/http.py", "requests.get(url, verify=False)\n"),
            "debug-on": ("app/main.py", "app.run(host='0.0.0.0', debug=True)\n"),
        }
        for rule, (name, text) in cases.items():
            with self.subTest(rule=rule):
                found = self.scan({name: text})
                self.assertEqual([x["rule"] for x in found], [rule], found)
                self.assertEqual(found[0]["file"], name)

    def test_safe_code_raises_nothing(self):
        found = self.scan({
            "app/db.py": "cur.execute(f\"UPDATE {table} SET {col} = ? WHERE id = ?\", (value, row_id))\n"
                         "cur.execute(\"SELECT * FROM users WHERE name = ?\", (name,))\n",
            "app/run.py": "subprocess.run([\"git\", \"status\"], check=True)\n",
            "app/load.py": "data = yaml.load(text, Loader=yaml.SafeLoader)\nliteral = ast.literal_eval(s)\n",
            "app/main.py": "app.run(debug=False)\nevaluate(x)\nretrieval(x)\n",
        })
        self.assertEqual(found, [])

    def test_tests_are_skipped_and_a_secret_is_never_repeated(self):
        key = "sk_live_" + "b" * 24
        found = self.scan({"tests/test_pay.py": f'KEY = "{key}"\n', "app/pay.py": f'KEY = "{key}"\n'})
        self.assertEqual([x["file"] for x in found], ["app/pay.py"])
        self.assertNotIn(key, found[0]["text"])

    def test_autolab_s_own_code_raises_nothing(self):
        """The first SQL rule fired 4 times on db.py's table names with values as parameters (12-06): no false alarms."""
        self.assertEqual(security.scan(ROOT / "autolab"), [])


if __name__ == "__main__":
    unittest.main()
