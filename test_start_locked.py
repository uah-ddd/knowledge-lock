"""python test_start_locked.py     tests the script with a stand-in for Claude; no model is used"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

def remove(folder):
    def writable(function, path, _):
        os.chmod(path, stat.S_IWRITE)
        function(path)
    shutil.rmtree(folder, onerror=writable)


class Case(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp(prefix="locked-test-")).resolve()
        self.addCleanup(remove, self.top)
        self.root, self.box = self.top / "app", self.top / "box"
        self.write({
            "src/orders/total.py": "def total(items):\n    return sum(items)\n",
            "src/orders/__init__.py": "", "src/__init__.py": "", "src/orders/internal.gen": "hidden",
            "src/prices/__init__.py": "def price(x):\n    return x * 2\n",
            "src/types.json": '{"money": "cents"}',
            "check.py": "import os,sys\nfrom src.orders.total import total\nfrom src.prices import price\nopen('shot.png','w').write('pic')\n"
                        "print('env', os.path.exists('.env'), 'hidden', os.path.exists('src/orders/internal.gen'), 'dep', os.path.exists('node_modules/x/i.js'))\n"
                        "print('total', total([price(1), price(2)]))\nsys.exit(total([price(1), price(2)]) != 6)\n",
            ".env": "PASSWORD=secret", ".env.test": "PASSWORD=test", ".gitignore": "node_modules\n.env\n.env.test\nlocal.db\n", "local.db": "data",
            "node_modules/x/i.js": "dependency"})
        for args in (["init", "-q"], ["add", "-A"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        self.write({"lock.md": "# GOAL\nTotals are right."}, self.top)

    def write(self, files, root=None):
        for name, text in files.items():
            path = (root or self.root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def start(self, agent, *more, lock="lock.md", test=f'quick="{sys.executable}" check.py'):
        """agent: Python code that plays Claude, in its folder."""
        self.write({"agent.py": "import json,subprocess,sys\nfrom pathlib import Path\norder=sys.stdin.read()\n"
                    + agent + "\nprint(json.dumps({'type':'result','subtype':'success','result':'done','permission_denials':[]}))\n"}, self.top)
        fake = self.top / ("claude.cmd" if os.name == "nt" else "claude")
        fake.write_text(f'@"{sys.executable}" "{self.top / "agent.py"}"\n' if os.name == "nt" else f'#!/bin/sh\nexec "{sys.executable}" "{self.top / "agent.py"}"\n')
        fake.chmod(0o755)
        r = subprocess.run([sys.executable, str(HERE / "start_locked.py"), str(self.box), str(self.top / lock), "--project", str(self.root),
                            "--module", "src/orders", "--test", test, *more], capture_output=True, encoding="utf-8",
                           env={**os.environ, "LOCKED_CLAUDE": str(fake)})
        report = self.top / "box.log/REPORT.json"
        return r.returncode, r.stdout + r.stderr, json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}

    def test_what_the_agent_gets(self):
        code, out, _ = self.start("print(open('src/types.json').read()); Path('seen.txt').write_text('\\n'.join(sorted(p.as_posix() for p in Path('.').rglob('*') if p.is_file())))",
                                  "--give", "src/types.json", "--hide", "internal.gen")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.box / "seen.txt").read_text().split(), ["src/orders/__init__.py", "src/orders/total.py", "src/types.json"])

    def test_stage_has_the_rest_but_no_secrets(self):
        code, out, _ = self.start("", "--hide", "internal.gen", "--link", "node_modules", "--back", "*.png")
        kept = self.top / "box.log/tests/quick"
        self.assertIn("env False hidden True dep True", (kept / "output.txt").read_text())
        self.assertTrue((kept / "shot.png").is_file())
        self.assertEqual((self.root / "node_modules/x/i.js").read_text(), "dependency", "the linked folder must survive")
        self.assertFalse((self.root / "shot.png").exists())

    def test_the_agent_does_not_hear_of_the_tests(self):
        self.start("Path('o.txt').write_text(order+' '.join(sys.argv))")
        said = (self.box / "o.txt").read_text()
        self.assertNotIn("check.py", said)
        self.assertNotIn("quick", said)

    def test_no_notes_from_other_sessions(self):
        self.start("import os; Path('o.txt').write_text(os.environ.get('CLAUDE_CODE_DISABLE_AUTO_MEMORY', ''))")
        self.assertEqual((self.box / "o.txt").read_text(), "1")

    def test_show(self):
        self.write({"a.png": "old", "b.png": "new"}, self.top)
        look = "Path('o.txt').write_text(order+'|'.join(p.name for p in Path('seen').glob('*')))"
        self.start(look, "--show", str(self.top / "a.png"))
        code, out, report = self.start(look, "--go-on", "--show", str(self.top / "b.png"))
        said = (self.box / "o.txt").read_text()
        self.assertIn("seen/b.png", said)
        self.assertTrue(said.endswith("b.png"))
        self.assertNotIn("a.png", said, "only what is shown now")
        self.assertEqual((code, report["changed"]), (0, []), out)

    def test_added_file(self):
        self.write({"check.py": "print(open('.env.test').read())"})
        self.assertIn("ok", self.start("", "--add", ".env.test")[1])

    def test_script_checks_the_result_itself(self):
        code, out, report = self.start("Path('src/orders/total.py').write_text('def total(items): return 0')")
        self.assertEqual((code, report["changed"], report["tests"]), (1, ["src/orders/total.py"], {"quick": 1}), out)
        self.assertIn("sum", (self.root / "src/orders/total.py").read_text(), "the project is never changed")

    def test_wishes_are_not_delivered(self):
        code, out, report = self.start(
            "p=Path('lab/if/src/orders/total.py'); p.parent.mkdir(parents=True); p.write_text('def total(items): return 7')\n"
            "Path('lab/REQUESTS.md').write_text('MODULE prices')")
        self.assertEqual((code, report["tests"], report["changed"]), (0, {"quick": 0}, []), out)
        self.assertIn("MODULE prices", out)

    def test_new_and_deleted_files_reach_the_test(self):
        self.write({"check.py": "import os,sys;sys.exit(not(os.path.exists('src/orders/new.py') and not os.path.exists('src/orders/total.py')))"})
        code, out, report = self.start("Path('src/orders/new.py').write_text(''); Path('src/orders/total.py').unlink()")
        self.assertEqual((code, report["changed"]), (0, ["src/orders/new.py", "src/orders/total.py"]), out)

    def test_hanging_test_is_stopped_with_its_children(self):
        beat = "import time\nwhile 1: open(r'%s','a').write('x'); time.sleep(.1)" % (self.top / "beat")
        self.write({"check.py": f"import subprocess,sys,time\nsubprocess.Popen([sys.executable,'-c',{beat!r}]); print('started',flush=True); time.sleep(60)"})
        code, out, report = self.start("", "--test-minutes", "0.05")
        self.assertEqual((code, report["tests"]), (1, {"quick": None}))
        size = (self.top / "beat").stat().st_size
        import time
        time.sleep(1)
        self.assertEqual((self.top / "beat").stat().st_size, size, "a child survived")

    def test_traces(self):
        self.write({"bad.md": "See C:/work/app and /home/me/x and ../other and prices.py; docs https://a.b/c.html"}, self.top)
        code, out, _ = self.start("", lock="bad.md")
        for x in ("C:/work/app", "/home/me/x", "../other", "prices.py"):
            self.assertIn(x, out)
        self.assertNotIn("c.html", out)
        self.assertFalse(self.box.exists())

    def test_files_to_create_are_no_traces(self):
        self.write({"new.md": "write a.py and src/report/b.py", "bad.md": "write a.py; see src/prices/c.py"}, self.top)
        self.assertIn("no traces", self.start("", "--module", "src/report", "--check", lock="new.md")[1])
        out = self.start("", "--module", "src/report", "--check", lock="bad.md")[1]
        self.assertIn("src/prices/c.py", out)
        self.assertNotIn(": a.py", out)

    def test_nothing_is_overwritten(self):
        self.box.mkdir()
        self.assertIn("exists already", self.start("")[1])

    def test_go_on(self):
        self.start("Path('src/orders/total.py').write_text('def total(items): return 6')")
        code, out, report = self.start("Path('order.txt').write_text(order)", "--go-on")
        self.assertEqual((code, report["changed"]), (0, ["src/orders/total.py"]), out)
        self.assertEqual((self.box / "order.txt").read_text().strip(), "# GOAL\nTotals are right.")

    def test_go_on_keeps_the_options(self):
        self.start("Path('src/orders/total.py').write_text('def total(items): return 0')")
        r = subprocess.run([sys.executable, str(HERE / "start_locked.py"), str(self.box), str(self.top / "lock.md"), "--go-on"],
                           capture_output=True, encoding="utf-8", env={**os.environ, "LOCKED_CLAUDE": str(self.top / ("claude.cmd" if os.name == "nt" else "claude"))})
        self.assertIn("quick FAILED", r.stdout, r.stderr)

    def test_new_module(self):
        self.write({"check.py": "import sys; from src.report.a import x; sys.exit(x != 1)"})
        code, out, report = self.start("Path('o.txt').write_text(order); Path('src/report').mkdir(parents=True, exist_ok=True); Path('src/report/a.py').write_text('x = 1')", "--module", "src/report")
        self.assertIn("Not there yet, you create it: src/report.", (self.box / "o.txt").read_text())
        self.assertEqual((code, report["changed"]), (0, ["src/report/a.py"]), out)
        self.assertIn("new, not in the project so far: src/report", out)

    def test_project_changed_meanwhile(self):
        self.start("")
        self.write({"src/orders/total.py": "def total(items): return 1 + 5"})
        _, out, report = self.start(f"Path(r'{self.root}','src/orders/total.py').write_text('x=1')", "--go-on")
        self.assertEqual(report["project_changed_meanwhile"], ["src/orders/total.py"], out)


if __name__ == "__main__":
    unittest.main()
