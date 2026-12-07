"""The code fingerprint a judge verdict records, through the public entry points, in throwaway projects.

The judge gate (finish), the receipt and the coordinator's state compare it with the fingerprint of the code now.
Git skips hashing a file whose size and timestamps (whole seconds) match its index entry, so the fingerprint must
come from the files' content: a same-size edit made within the second of an index write, or one that keeps the
file's mtime, is still a change.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest


HARNESS = Path(__file__).resolve().parents[1]
TASK = "1.1"
SPEC = """# Spec 1.1: Item

Task: 1.1
PRD: none

## Context
A change.

## Requirements
- REQ-1.1-1: The system shall do one thing.

## Acceptance criteria
- AC-1.1-1 (REQ-1.1-1): Given a, when b, then c.

## Non-functional requirements
- none

## Architecture
ADRs: ADR-001
Tech requirements:
- Keep the current module layout.

## Skills
- code-quality: all code

## Open questions
- none

## Approval
"""
JUDGE_PASS = {"verdict": "pass", "task": TASK, "findings": [], "summary": "s",
              "criteria": [{"id": "AC-1.1-1", "met": True, "evidence": "e", "tests": ["test_app"]}],
              "tests": {"command": "true", "result": "passed"}}
STALE = "The code changed after the judge passed task 1.1"


def environment(**settings):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_") and k != "CLAUDE_PROJECT_DIR"}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.com",
               GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.com", PYTHONDONTWRITEBYTECODE="1",
               HARNESS_VERIFY="off", HARNESS_REVIEW="off", HARNESS_DELIVER="off", HARNESS_TEST_CMD="true")
    env.update(settings)
    return env


def within_one_second(steps):
    """Run steps inside one wall-clock second, then wait for the next second. False if the clock ticked meanwhile."""
    # Linux stamps files with a clock that can lag by a scheduler tick, so start clear of the second's edge.
    while not 0.05 < time.time() % 1 < 0.3:
        time.sleep(0.005)
    second = int(time.time())
    steps()
    if int(time.time()) != second:
        return False
    while int(time.time()) == second:
        time.sleep(0.02)
    return True


class Project:
    """A project with the harness installed and task 1.1 [WIP], its spec and an acceptance test committed."""

    def __init__(self, root):
        self.root = root
        root.mkdir()
        self.git("init", "-q", "-b", "main")
        subprocess.run([str(HARNESS / "bootstrap.sh"), str(root)], env=environment(), check=True, capture_output=True)
        self.write("backbone/specs/1.1.md", SPEC)
        with open(root / "backbone/3-TASKS.md", "a", encoding="utf-8") as tasks:
            tasks.write("- [WIP] **Task 1.1: Item** (spec: backbone/specs/1.1.md)\n")
        self.write("tests/test_app.py", "def test_app():  # AC-1.1-1\n    pass\n")
        self.commit("chore: adopt the harness, start task 1.1")

    def git(self, *args):
        return subprocess.run(["git"] + list(args), cwd=self.root, env=environment(), check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def harness(self, *args):
        result = subprocess.run(["python3", "-B", str(self.root / "scripts/harness/lib/harness.py")] + list(args),
                                cwd=self.root, env=environment(), capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr

    def hook(self, name, data):
        result = subprocess.run(
            ["python3", "-B", str(self.root / "scripts/harness/lib/harness.py"), "hook", name],
            cwd=self.root, capture_output=True, text=True, env=environment(CLAUDE_PROJECT_DIR=str(self.root)),
            input=json.dumps(data))
        return result.returncode, result.stdout + result.stderr

    def judge_stop(self):
        return self.hook("judge-stop", {"agent_type": "judge", "last_assistant_message":
                                        "Done.\n\n```json\n%s\n```" % json.dumps(JUDGE_PASS)})[1]

    def judge_pass(self):
        out = self.judge_stop()
        if "task 1.1: PASS" not in out:
            raise AssertionError("the judge pass was not recorded: %s" % out)

    def review_stop(self, lens):
        report = {"lens": lens, "task": TASK, "verdict": "pass", "findings": [], "summary": "s"}
        return self.hook("review-stop", {"agent_type": "reviewer", "last_assistant_message":
                                         "Done.\n\n```json\n" + json.dumps(report) + "\n```"})[1]

    def pre_tool_use(self, tool, tool_input):
        return self.hook("pre-tool-use", {"tool_name": tool, "tool_input": tool_input, "cwd": str(self.root)})

    def finish_line(self):
        """Mark task 1.1 done by plain file I/O, as a finish made outside the hooks would."""
        tasks = self.root / "backbone/3-TASKS.md"
        text = tasks.read_text(encoding="utf-8")
        tasks.write_text(text.replace("- [WIP] **Task 1.1", "- [x] **Task 1.1"), encoding="utf-8")

    def commit_checked(self, message):
        """git commit with the pre-commit hook verifying the staged state against the recorded passes."""
        result = subprocess.run(["git", "commit", "-qm", message], cwd=self.root, capture_output=True, text=True,
                                env=environment(HARNESS_VERIFY="block", HARNESS_SPEC_GATE="off"))
        return result.returncode, result.stdout + result.stderr

    def judge_pass_current(self):
        """Whether the coordinator's state calls the judge pass current, i.e. on the code as it is now."""
        _, out = self.harness("state", "--json")
        return next(t for t in json.loads(out)["tasks"] if t["task"] == TASK)["judge"]["current"]

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


def new_project(test):
    temp = tempfile.TemporaryDirectory(prefix="code fingerprint ")
    test.addCleanup(temp.cleanup)
    return Project(Path(temp.name).resolve() / "project")


class SameSecondEdit(unittest.TestCase):
    """src/app.py staged as 'a', then rewritten to 'b' (same size) within the second of that index write: from the
    next second on, its size and timestamps match the index entry although its content does not."""

    def setUp(self):
        self.project = new_project(self)

        def stage_then_rewrite():
            self.project.write("src/app.py", "VALUE = 'a'\n")
            self.project.git("add", "-A")
            self.project.write("src/app.py", "VALUE = 'b'\n")

        if not any(within_one_second(stage_then_rewrite) for _ in range(5)):
            self.fail("could not stage and rewrite src/app.py within one second")

    def test_committing_the_judged_code_keeps_its_judge_pass(self):
        self.project.judge_pass()
        self.project.commit("feat: task 1.1")

        code, out = self.project.harness("receipt", TASK)

        self.assertEqual(code, 0, out)

    def test_restoring_the_staged_version_after_the_judge_needs_a_new_judge_pass(self):
        self.project.judge_pass()
        self.project.git("checkout", "--", "src/app.py")

        code, out = self.project.harness("finish", TASK)

        self.assertEqual(code, 1, out)
        self.assertIn(STALE, out)


class KeptMtime(unittest.TestCase):
    def test_a_same_size_edit_that_keeps_the_mtime_needs_a_new_judge_pass(self):
        project = new_project(self)
        # With ctime not trusted (as on file systems that change it behind git's back), git has only the mtime and
        # the size to tell that a file changed, and it trusts them for a file older than the index: dated 2020.
        project.git("config", "core.trustctime", "false")
        app = project.write("src/app.py", "VALUE = 'a'\n")
        os.utime(app, (1577836800, 1577836800))
        project.commit("feat: app")
        project.judge_pass()

        project.write("src/app.py", "VALUE = 'b'\n")
        os.utime(app, (1577836800, 1577836800))   # the old mtime again, as cp -p and touch -r leave it
        code, out = project.harness("finish", TASK)

        self.assertEqual(code, 1, out)
        self.assertIn(STALE, out)


class WhatCounts(unittest.TestCase):
    def setUp(self):
        self.project = new_project(self)
        self.project.write(".gitignore", "*.log\nbuild/\n")
        self.project.write("build/bundle.js", "a\n")
        self.project.git("add", "-f", "build/bundle.js")
        self.project.commit("build: bundle")
        self.project.judge_pass()

    def test_a_new_untracked_file_makes_the_judge_pass_stale(self):
        self.project.write("src/new.py", "VALUE = 1\n")

        self.assertFalse(self.project.judge_pass_current())

    def test_an_ignored_file_leaves_the_judge_pass_current(self):
        self.project.write("debug.log", "trace\n")

        self.assertTrue(self.project.judge_pass_current())

    def test_a_tracked_file_that_matches_gitignore_still_counts(self):
        self.project.write("build/bundle.js", "rebuilt\n")

        self.assertFalse(self.project.judge_pass_current())


class UntrackedFiles(unittest.TestCase):
    """A file git neither tracks nor ignores counts in the code fingerprint, but a commit holds only what is staged, so
    a pass over it could never match the commit, as a Finder .DS_Store showed in the docs pilot."""

    def setUp(self):
        self.project = new_project(self)
        # GIT_CONFIG_GLOBAL leaves git's default excludes file (~/.config/git/ignore) in force, and on a Mac it
        # often ignores .DS_Store.
        self.project.git("config", "core.excludesFile", os.devnull)
        self.project.write("src/app.py", "VALUE = 1\n")
        self.project.git("add", "src/app.py")

    def test_a_judge_pass_over_a_stray_file_is_not_recorded_and_names_it(self):
        self.project.write(".DS_Store", "finder\n")

        out = self.project.judge_stop()

        self.assertIn("untracked files outside backbone/: .DS_Store", out)
        self.assertFalse((self.project.root / "backbone/.verdicts/1.1.judge.json").exists())

    def test_a_review_pass_over_a_stray_file_is_not_recorded_and_names_it(self):
        self.project.judge_pass()
        self.project.write(".DS_Store", "finder\n")

        out = self.project.review_stop("correctness")

        self.assertIn("untracked files outside backbone/: .DS_Store", out)
        self.assertFalse((self.project.root / "backbone/.verdicts/1.1.review.json").exists())

    def test_staging_the_tasks_new_file_lets_the_judge_pass_be_recorded(self):
        self.project.write("src/new.py", "VALUE = 2\n")
        self.assertIn("untracked files outside backbone/: src/new.py", self.project.judge_stop())

        self.project.git("add", "src/new.py")

        self.project.judge_pass()

    def test_starting_the_judge_or_a_reviewer_over_a_stray_file_is_refused_until_it_is_gone(self):
        stray = self.project.write(".DS_Store", "finder\n")
        judge = {"subagent_type": "agentic-harness:judge", "description": "judge", "prompt": "Judge task 1.1."}
        reviewer = dict(judge, subagent_type="agentic-harness:reviewer")

        judge_code, judge_out = self.project.pre_tool_use("Agent", judge)
        reviewer_code, reviewer_out = self.project.pre_tool_use("Agent", reviewer)
        stray.unlink()
        after_code, after_out = self.project.pre_tool_use("Agent", judge)

        self.assertEqual(judge_code, 2, judge_out)
        self.assertIn(".DS_Store", judge_out)
        self.assertEqual(reviewer_code, 2, reviewer_out)
        self.assertIn(".DS_Store", reviewer_out)
        self.assertEqual(after_code, 0, after_out)

    def test_a_stray_file_that_appears_after_the_judge_pass_does_not_block_the_commit(self):
        self.project.judge_pass()
        self.project.write(".DS_Store", "finder\n")
        self.project.finish_line()
        self.project.git("add", "backbone", "src/app.py")

        code, out = self.project.commit_checked("feat: task 1.1")

        self.assertEqual(code, 0, out)

    def test_a_code_change_after_the_judge_pass_is_still_refused_at_commit(self):
        self.project.judge_pass()
        self.project.write("src/app.py", "VALUE = 2\n")
        self.project.finish_line()
        self.project.git("add", "-A")

        code, out = self.project.commit_checked("feat: task 1.1")

        self.assertEqual(code, 1, out)
        self.assertIn("The committed code differs from the code the judge passed", out)

    def test_a_file_the_excludes_file_ignores_blocks_neither_the_pass_nor_the_commit(self):
        excludes = self.project.root.parent / "excludes"
        excludes.write_text(".DS_Store\n", encoding="utf-8")
        self.project.git("config", "core.excludesFile", str(excludes))
        self.project.write(".DS_Store", "finder\n")
        self.project.judge_pass()
        self.project.finish_line()
        self.project.git("add", "-A")

        code, out = self.project.commit_checked("feat: task 1.1")

        self.assertEqual(code, 0, out)

    def test_finish_names_a_stray_that_made_the_pass_stale_and_deleting_it_restores_the_pass(self):
        self.project.judge_pass()
        stray = self.project.write(".DS_Store", "finder\n")

        code, out = self.project.harness("finish", TASK)
        stray.unlink()

        self.assertEqual(code, 1, out)
        self.assertIn(STALE, out)
        self.assertIn(".DS_Store", out)
        self.assertTrue(self.project.judge_pass_current())


if __name__ == "__main__":
    unittest.main()
