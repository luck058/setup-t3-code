"""Checks for record: python3 skills/cross-check/scripts/test_record.py (exits non-zero on failure)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RECORD = Path(__file__).with_name("record")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}


class RecordTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / "state"
        self.repo = self.root / "proj"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / ".gitignore").write_text("ignored.txt\n")
        (self.repo / "a.py").write_text("def f(x):\n    if x:\n        return 1\n    return 2\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, check=True, text=True,
                              capture_output=True, env={**os.environ, **GIT_ENV}).stdout

    def record(self, *args, cwd=None, path=None, code=0):
        env = {**os.environ, "AGENT_COLLAB_HOME": str(self.state)}
        if path is not None:
            env["PATH"] = path
        run = subprocess.run([sys.executable, str(RECORD), *args], cwd=cwd or self.repo,
                             text=True, capture_output=True, env=env)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def events(self, kind):
        lines = (self.state / "events.jsonl").read_text().splitlines()
        return [e for e in map(json.loads, lines) if e["type"] == kind]

    def start_call(self, *extra, mode="falsify"):
        self.record("start", "--task", "t", "--title", "x")
        return self.record("call", "--task", "t", "--mode", mode, "--phase", "review",
                           "--origin", "gate", *extra).strip()

    def ok_result(self, call, findings="1", code=0):
        report = self.root / "report.md"
        report.write_text("reply")
        return self.record("result", "--task", "t", "--call", call, "--status", "ok",
                           "--report", str(report), "--findings", findings, code=code)

    def dispose(self, *args, code=0):
        return self.record("dispose", "--task", "t", "--call", "c01", "--note", "n", *args,
                           code=code)

    def stats_row(self, table, row):
        """The cells of one row of one `stats` table, keyed by column name."""
        lines = iter(self.record("stats").splitlines())
        for line in lines:
            if line.split()[:1] == [table]:
                header = line.split()[1:]
                for body in lines:
                    if not body.strip():
                        break
                    if body.split()[0] == row:
                        return dict(zip(header, map(int, body.split()[1:])))
        self.fail(f"no row {row} in table {table}")

    def test_declined_unlikely_closes_a_should_and_counts_apart(self):
        self.ok_result(self.start_call())
        self.dispose("--finding", "F1", "--severity", "should", "--outcome", "declined-unlikely",
                     "--likelihood", "rare", "--adds-complexity", "yes", "--trigger", "two leads race")
        self.assertNotIn("WITHOUT A DISPOSITION", self.record("summary", "--task", "t"))
        row = self.stats_row("mode", "falsify")
        self.assertEqual((row["unlikely"], row["fixed"], row["rebutted"]), (1, 0, 0))
        self.assertEqual(self.stats_row("likelihood", "rare")["unlikely"], 1)
        self.assertEqual(self.events("dispose")[0]["trigger"], "two leads race")

    def test_declined_unlikely_outside_the_rule_is_refused(self):
        self.ok_result(self.start_call())
        base = ["--finding", "F1", "--severity", "should", "--outcome", "declined-unlikely"]
        self.dispose(*base, "--likelihood", "occasional", "--adds-complexity", "yes",
                     "--trigger", "x", code=2)
        self.dispose(*base, "--likelihood", "rare", "--adds-complexity", "no", "--trigger", "x",
                     code=2)
        self.dispose(*base, "--likelihood", "rare", "--adds-complexity", "yes", code=2)
        self.dispose("--finding", "F1", "--severity", "should", "--outcome", "declined", code=2)
        self.assertEqual(self.events("dispose"), [])

    def test_a_finding_list_logs_one_event_each(self):
        self.ok_result(self.start_call(), findings="2")
        self.dispose("--finding", "F1,,F2", "--severity", "nit", "--outcome", "fixed", code=2)
        self.dispose("--finding", "F1, F2", "--severity", "should", "--outcome", "fixed")
        self.assertEqual([e["finding"] for e in self.events("dispose")], ["F1", "F2"])

    def test_rounds_are_stored_inherited_by_retries_and_tallied(self):
        call = self.start_call("--round", "2")
        self.record("result", "--task", "t", "--call", call, "--status", "failed")
        self.record("call", "--task", "t", "--retry-of", call)
        self.record("call", "--task", "t", "--mode", "audit", "--phase", "plan", "--origin", "gate")
        self.assertEqual([e["round"] for e in self.events("call")], [2, 2, None])
        self.assertEqual(self.stats_row("round", "2")["calls"], 2)
        self.assertEqual(self.stats_row("round", "unknown")["calls"], 1)

    def test_a_blind_result_logs_zero_findings(self):
        call = self.start_call(mode="blind")
        self.ok_result(call, findings="1", code=2)
        self.ok_result(call, findings="0")

    def test_a_linked_worktree_files_tasks_under_the_repo(self):
        worktree = self.root / "wt-folder"
        self.git("worktree", "add", "-q", str(worktree))
        self.record("start", "--task", "new", "--title", "x", cwd=worktree)
        self.assertTrue((self.state / "tasks" / "proj" / "new" / "record.md").exists())
        old = self.state / "tasks" / "wt-folder" / "old"  # keyed by an earlier version
        old.mkdir(parents=True)
        (old / "record.md").write_text("# old\n")
        self.assertIn("Task wt-folder/old", self.record("summary", "--task", "old", cwd=worktree))
        self.record("summary", "--task", "old", "--repo", "proj", cwd=worktree, code=2)

    def test_result_snapshots_the_tree_and_leaves_staging_alone(self):
        (self.repo / "a.py").write_text("staged\n")
        self.git("add", "a.py")
        (self.repo / "a.py").write_text("unstaged\n")
        (self.repo / "new.txt").write_text("untracked\n")
        (self.repo / "ignored.txt").write_text("ignored\n")
        call = self.start_call()
        staged = self.git("diff", "--cached")
        self.ok_result(call)
        snap = self.events("result")[0]["snapshot"]
        self.assertEqual(self.git("show", f"{snap}:a.py"), "unstaged\n")
        self.assertEqual(self.git("show", f"{snap}:new.txt"), "untracked\n")
        self.assertNotIn("ignored.txt", self.git("ls-tree", "--name-only", snap))
        self.assertEqual(self.git("rev-parse", f"refs/agent-collab/snapshots/{snap}").strip(), snap)
        self.assertEqual(self.git("diff", "--cached"), staged)
        self.assertEqual(self.git("status", "--short"), "MM a.py\n?? new.txt\n")

    def test_no_snapshot_when_the_checkout_changed(self):
        call = self.start_call()
        (self.repo / "a.py").write_text("changed\n")
        self.ok_result(call, code=4)
        self.assertIsNone(self.events("result")[0]["snapshot"])

    @unittest.skipUnless(shutil.which("lizard"), "lizard not installed")
    def test_complexity_flags_a_new_case_and_lists_unmeasured_files(self):
        (self.repo / "run.sh").write_text("g() {\n  echo a\n}\n")
        (self.repo / "tool").write_text("#!/usr/bin/env python3\n")
        self.ok_result(self.start_call())
        (self.repo / "a.py").write_text(
            "def f(x):\n    if x:\n        return 1\n    elif x < 0:\n        return 3\n    return 2\n")
        (self.repo / "run.sh").write_text("g() {\n  if [ -n \"$1\" ]; then echo a; fi\n}\n")
        (self.repo / "tool").write_text("#!/usr/bin/env python3\nif True:\n    pass\n")
        out = self.record("complexity", "--task", "t", "--call", "c01")
        self.assertIn("a.py  2 -> 3  (+1)", out)
        self.assertIn("unmeasured: run.sh, tool", out)
        self.assertIn("NEW CASE: summed complexity rose in 1 file(s)", out)

    @unittest.skipUnless(shutil.which("lizard"), "lizard not installed")
    def test_complexity_measures_swapped_renamed_and_duplicate_files(self):
        three = "def g(x):\n    if x:\n        return 1\n    elif x < 0:\n        return 3\n    return 2\n"
        (self.repo / "b.py").write_text(three)
        (self.repo / "c.py").write_text("def h(x):\n    return x\n")
        self.ok_result(self.start_call())
        two = (self.repo / "a.py").read_text()
        (self.repo / "a.py").write_text(three)
        (self.repo / "b.py").write_text(two)
        (self.repo / "c.py").rename(self.repo / "d.py")
        (self.repo / "e.py").write_text(three)  # same content as a.py now
        out = self.record("complexity", "--task", "t", "--call", "c01")
        self.assertIn("a.py  2 -> 3  (+1)", out)
        self.assertIn("b.py  3 -> 2  (-1)", out)
        self.assertIn("c.py => d.py  1 -> 1\n", out)
        self.assertIn("e.py  0 -> 3  (+3)", out)

    def test_complexity_refuses_a_snapshot_missing_from_this_repo(self):
        self.ok_result(self.start_call())
        clone = self.root / "clone" / "proj"
        self.git("clone", "-q", "--no-local", str(self.repo), str(clone))
        self.record("complexity", "--task", "t", "--call", "c01", cwd=clone, code=2)

    def test_complexity_without_lizard_reports_it(self):
        self.ok_result(self.start_call())
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        (bin_dir / "git").symlink_to(shutil.which("git"))
        out = self.record("complexity", "--task", "t", "--call", "c01", path=str(bin_dir))
        self.assertIn("lizard not installed", out)


if __name__ == "__main__":
    unittest.main()
