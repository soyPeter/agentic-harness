"""The Orca assembly check (ADR-013; option B of docs/research/2026-11-parallel-task-scope-and-assembly-plan.md).

With `orca --merge`, a finished task whose base gained commits its branch lacks is first merged with the base in its
own worktree and tested there with HARNESS_TEST_CMD. Only a green run reaches the base; a red one is escalated at
once with the failing output. A base that did not move is merged as before, with no extra test run; when git refuses
that merge all the same (an untracked file in the base checkout), the task is reported as not merged.

Each case is one coordinator run over a throwaway project, with tests/fake-orca.py standing in for the orca CLI. The
project's test command logs the tree it ran on: the feature files it saw, and whether the work in that tree was
committed. The judge's recorder runs the test command too, on a task's uncommitted work; the coordinator's run after an
integration is the only one on a committed tree.
"""
import json
import re
import shutil
import unittest

from factory_fixture import ROOT, Project

FAILING_LINE = "FAIL: feature 1.1 and feature 1.2 disagree"
COMBINED = """#!/bin/sh
# Green for every tree but one: the features of tasks 1.1 and 1.2 each pass alone and disagree together.
features=$(ls src/feature_*.py 2>/dev/null | tr '\\n' ' ')
if [ -z "$(git status --porcelain --untracked-files=no)" ]; then tree=committed; else tree=uncommitted; fi
echo "$tree $features" >> "$ASSEMBLY_LOG"
if [ -f src/feature_1_1.py ] && [ -f src/feature_1_2.py ]; then
  echo "%s"
  exit 1
fi
echo "ok"
""" % FAILING_LINE


def feature(task):
    return "src/feature_%s.py" % task.replace(".", "_")


class MergeRun(object):
    """One `harness.py orca --parallel 2 --merge` run over a fresh project. Its tasks have specs the user approved and
    are committed on the base (main) before the run. after: {task: the task it waits for}. untracked: {path: text} of
    files left uncommitted in the base checkout before the run."""

    def __init__(self, name, tasks, after=None, untracked=None):
        self.p = Project("orca assembly %s " % name)
        fake = self.p.base / "fake-orca.py"
        shutil.copy(str(ROOT / "tests/fake-orca.py"), str(fake))
        fake.chmod(0o755)
        self.state_file = self.p.base / "orca-state.json"
        self.worktrees = self.p.base / "worktrees"
        self.log_file = self.p.base / "assembly.log"
        self.p.env.update(HARNESS_AUTONOMY="autonomous", HARNESS_ORCA_BIN=str(fake), HARNESS_ORCA_LAUNCH_WAIT="0",
                          FAKE_ORCA_STATE=str(self.state_file), FAKE_ORCA_WT=str(self.worktrees),
                          HARNESS_TEST_CMD="sh tests/combined.sh", ASSEMBLY_LOG=str(self.log_file))
        self.p.write("tests/combined.sh", COMBINED)
        for task in tasks:
            spec = "backbone/specs/%s.md" % task
            waits = " (after: %s)" % after[task] if task in (after or {}) else ""
            self.p.write("backbone/3-TASKS.md", self.p.read("backbone/3-TASKS.md")
                         + "- [ ] **Task %s: Feature %s** (spec: %s)%s\n" % (task, task, spec, waits))
            self.p.write(spec, self.p.spec_text(task, "Feature %s" % task, change_class="Change-Class: feature"))
            self.p.grill_pass(task)
            self.p.write(spec, self.p.read(spec) + "Approved-by: Ana (2026-11-01)\n")
        self.p.commit("chore: tasks %s" % ", ".join(tasks))
        for path, text in (untracked or {}).items():
            self.p.write(path, text)
        # The coordinator refuses to start in autonomous mode while verify is off, as the fixture has it for its own
        # commits.
        result = self.p.harness("orca", "--tasks", ",".join(tasks), "--parallel", "2", "--merge", "--wait-ms", "10",
                                check=False, env={"HARNESS_VERIFY": "block"})
        self.out = result.stdout + result.stderr

    def cleanup(self):
        self.p.cleanup()

    def outcome(self, task):
        """The task's outcome in the run's report: what follows `task <id>: ` on its line."""
        line = re.search(r"(?m)^  task %s: (.*)$" % re.escape(task), self.out)
        return line.group(1) if line else "no outcome for task %s in:\n%s" % (task, self.out)

    def first_merged(self):
        """The task the coordinator merged into the base first, from its log."""
        merged = re.findall(r"(?m)^orca: task (\S+) merged$", self.out)
        if not merged:
            raise AssertionError("the coordinator merged no task:\n%s" % self.out)
        return merged[0]

    def base_subjects(self):
        return self.p.command("git", "log", "--format=%s", "main").stdout.splitlines()

    def in_base_checkout(self, task):
        return (self.p.path / feature(task)).is_file()

    def integrations(self):
        return self.p.json("report", "--json")["orca_integrations"]

    def test_runs(self, tree):
        """The feature files each run of the test command saw, for the runs on a committed or an uncommitted tree."""
        lines = self.log_file.read_text(encoding="utf-8").splitlines() if self.log_file.exists() else []
        return [line.split()[1:] for line in lines if line.split()[0] == tree]

    def worker_steps(self):
        specs = json.loads(self.state_file.read_text(encoding="utf-8")).get("specs", [])
        return [re.match(r'Harness (?:step for task \S+ \("[^"]*"\): (\w+)|question)', spec).group(1) for spec in specs]


class RedAssembly(unittest.TestCase):
    """Two parallel tasks that change different files, each green alone and red together: the second one merges
    cleanly onto the base the first one moved, and must not reach it."""

    @classmethod
    def setUpClass(cls):
        cls.orca = MergeRun("red", ["1.1", "1.2"])
        cls.first = cls.orca.first_merged()
        cls.second = {"1.1": "1.2", "1.2": "1.1"}[cls.first]

    @classmethod
    def tearDownClass(cls):
        cls.orca.cleanup()

    def test_only_the_first_task_reaches_the_base(self):
        subjects = self.orca.base_subjects()

        self.assertIn("chore: merge task %s (harness-task-%s)" % (self.first, self.first), subjects)
        self.assertEqual([s for s in subjects if "merge task %s" % self.second in s], [], self.orca.out)
        self.assertTrue(self.orca.in_base_checkout(self.first))
        self.assertFalse(self.orca.in_base_checkout(self.second), self.orca.out)
        self.assertEqual(self.orca.outcome(self.first), "done; merged into main")

    def test_the_refused_task_outcome_names_the_command_its_exit_code_and_the_failing_line(self):
        outcome = self.orca.outcome(self.second)

        self.assertRegex(outcome, r"^done; not merged: the tests fail after integrating: .* \(escalated\)$")
        self.assertIn("sh tests/combined.sh", outcome)
        self.assertIn("exited 1", outcome)
        self.assertIn(FAILING_LINE, outcome)

    def test_the_report_lists_the_open_escalation(self):
        listed = self.orca.out.partition("Open escalations")[2]

        self.assertRegex(listed, r"(?m)^  \[%s\] .*Task %s: integration$" % ((re.escape(self.second),) * 2),
                         self.orca.out)

    def test_the_task_worktree_has_an_open_integration_escalation_with_the_failing_line(self):
        escalations = self.orca.worktrees / ("harness-task-%s" % self.second) / "backbone/escalations.md"
        text = escalations.read_text(encoding="utf-8") if escalations.exists() else ""

        entry = text.partition("Task %s: integration\n" % self.second)[2]

        self.assertIn("- Status: open\n", entry, text or self.orca.out)
        self.assertRegex(entry, r"(?m)^- Reason: .*sh tests/combined\.sh exited 1.*%s" % re.escape(FAILING_LINE))

    def test_the_test_command_ran_on_a_tree_with_both_features(self):
        self.assertEqual(self.orca.test_runs("committed"), [[feature("1.1"), feature("1.2")]], self.orca.out)

    def test_each_task_alone_was_green(self):
        self.assertEqual(sorted(self.orca.test_runs("uncommitted")), [[feature("1.1")], [feature("1.2")]])

    def test_no_worker_is_started_for_the_red_run(self):
        self.assertNotIn("integrate", self.orca.worker_steps())


class GreenAssembly(unittest.TestCase):
    """Two parallel tasks whose combination passes: the second one is tested with the first, then merged."""

    @classmethod
    def setUpClass(cls):
        cls.orca = MergeRun("green", ["2.1", "2.2"])
        cls.first = cls.orca.first_merged()
        cls.second = {"2.1": "2.2", "2.2": "2.1"}[cls.first]

    @classmethod
    def tearDownClass(cls):
        cls.orca.cleanup()

    def test_both_tasks_reach_the_base(self):
        subjects = self.orca.base_subjects()

        self.assertIn("chore: merge task 2.1 (harness-task-2.1)", subjects, self.orca.out)
        self.assertIn("chore: merge task 2.2 (harness-task-2.2)", subjects, self.orca.out)
        self.assertTrue(self.orca.in_base_checkout("2.1"))
        self.assertTrue(self.orca.in_base_checkout("2.2"))

    def test_the_second_task_is_merged_after_the_tests_passed_on_the_combined_code(self):
        self.assertIn("orca: task %s: integrated with the base; the tests pass\n" % self.second, self.orca.out)
        self.assertEqual(self.orca.outcome(self.second),
                         "done; merged into main after the tests passed on the combined code")
        self.assertEqual(self.orca.outcome(self.first), "done; merged into main")

    def test_the_report_counts_one_integration(self):
        self.assertEqual(self.orca.integrations(), 1)

    def test_the_test_command_ran_once_on_the_combined_tree(self):
        self.assertEqual(self.orca.test_runs("committed"), [[feature("2.1"), feature("2.2")]])


class UnmovedBase(object):
    """A base that has no commit the task's branch lacks: the branch is merged as before, untested by the
    coordinator."""
    TASKS = ()
    AFTER = {}

    @classmethod
    def setUpClass(cls):
        cls.orca = MergeRun("unmoved", list(cls.TASKS), cls.AFTER)

    @classmethod
    def tearDownClass(cls):
        cls.orca.cleanup()

    def test_each_task_is_merged_with_the_outcome_it_always_had(self):
        outcomes = {task: self.orca.outcome(task) for task in self.TASKS}

        self.assertEqual(outcomes, dict.fromkeys(self.TASKS, "done; merged into main"))
        self.assertEqual([task for task in self.TASKS if not self.orca.in_base_checkout(task)], [])

    def test_nothing_is_integrated(self):
        self.assertNotIn("integrated with the base", self.orca.out)
        self.assertEqual(self.orca.integrations(), 0)

    def test_only_the_judge_ran_the_test_command(self):
        self.assertEqual(self.orca.test_runs("committed"), [])
        self.assertEqual(len(self.orca.test_runs("uncommitted")), len(self.TASKS), self.orca.out)


class SingleTask(UnmovedBase, unittest.TestCase):
    TASKS = ("3.1",)


class DependentPair(UnmovedBase, unittest.TestCase):
    """The second task starts once the first is on the base, so its worktree is made from the base it merges into."""
    TASKS = ("4.1", "4.2")
    AFTER = {"4.2": "4.1"}


class UntrackedFileInTheBaseCheckout(unittest.TestCase):
    """The base did not move, so the merge cannot conflict, but git still refuses it: an untracked file in the base
    checkout sits at the path of the task's feature file."""
    KEPT = "the user's own notes, never committed\n"

    @classmethod
    def setUpClass(cls):
        cls.orca = MergeRun("untracked", ["5.1"], untracked={feature("5.1"): cls.KEPT})

    @classmethod
    def tearDownClass(cls):
        cls.orca.cleanup()

    def test_the_task_is_not_merged_and_its_outcome_names_the_file(self):
        outcome = self.orca.outcome("5.1")

        self.assertEqual([s for s in self.orca.base_subjects() if "merge task 5.1" in s], [], self.orca.out)
        self.assertTrue(outcome.startswith("done; not merged: "), self.orca.out)
        self.assertIn(feature("5.1"), outcome)

    def test_the_untracked_file_keeps_its_content(self):
        self.assertEqual(self.orca.p.read(feature("5.1")), self.KEPT)

    def test_nothing_is_integrated(self):
        self.assertEqual(self.orca.integrations(), 0)


if __name__ == "__main__":
    unittest.main()
