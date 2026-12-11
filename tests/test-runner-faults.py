"""A red check that is the runner's fault goes to the user, not into a fix task.

On 7 Dec 2026 GitHub cancelled three macOS jobs of this repository's self-test for lack of a runner. A deliverer
reports that as `ci-failed` with a finding owned by the implementer, and `next` asked for a fix task: nothing told a
runner fault from a code defect. With HARNESS_CI_RUNNER_RERUN, _WAIT and _INSPECT (user-only regexes, empty by
default), `next` matches each recorded finding's issue and quoted log against them: a match is marked `runner_fault`
with the action to take, becomes the user's, and `run` parks the task as `tool_timeout`. The harness reruns nothing.

The rules "with no pattern set the findings are the recorded ones" and "a finding is marked exactly when the pattern
occurs in its text" are checked as properties (need hypothesis).
"""
import json
import os
import unittest

from factory_fixture import Project, final_message
from hypothesis_profiles import examples

try:
    from hypothesis import given, settings, strategies as st
except ImportError:
    given = None

PATTERN = "The job was not acquired by Runner of type hosted"
RUNNER_LOG = """self-test part 2 (macos-latest, 3.10): conclusion cancelled, 0 steps, no runner assigned
annotation (failure): The job was not acquired by Runner of type hosted even after multiple attempts
annotation (notice): Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times.
self-test (macos-latest, 3.10): self-test part 1 (macos-latest, 3.10): cancelled
self-test (macos-latest, 3.10): self-test part 2 (macos-latest, 3.10): cancelled
self-test (macos-latest, 3.10): ##[error]Process completed with exit code 1."""
# The deliverer's mistake the split exists to catch: a job no runner picked up, owned by the implementer.
NO_RUNNER = {"severity": "blocker", "issue": "self-test (macos-latest, 3.10) failed", "fix": "make the macOS jobs pass",
             "owner": "implementer", "log": RUNNER_LOG}
CODE_DEFECT = {"severity": "blocker", "issue": "test_search fails on mixed-case names",
               "fix": "lower-case both sides in search()", "owner": "implementer", "file": "src/search.py", "line": 2,
               "log": "FAIL: test_contains (tests.test_search.SearchTest)\nAssertionError: Lists differ: ['Ana'] != []"}
DISK_FULL = {"severity": "blocker", "issue": "build (self-hosted) failed", "fix": "make the build pass",
             "owner": "implementer", "log": "##[error]No space left on device"}
ACTIONS = {
    "rerun": "rerun the failed jobs (gh run rerun <run-id> --failed), then run the deliverer again",
    "wait": "wait for the runner or the provider to recover, then rerun the failed jobs and run the deliverer again",
    "inspect": "inspect the runner before any rerun (its disk, network and image), then rerun the failed jobs and run "
               "the deliverer again",
}
FIX_TASKS = "a fix task for each finding (or the user, for theirs), then deliver again"
NO_FIX_TASK = "the user, with no fix task (the runner failed, not the code): "
CHARACTERS_OF_A_FINDING_MATCHED = 8000
PR ="https://github.com/o/r/pull/1"
DELIVERING_AGENT = """task=$(printf '%s\\n' "$prompt" | sed -n 's/^Drive Task \\([^ ]*\\) .*/\\1/p')
sed -i.bak "s/^- \\[WIP\\] \\*\\*Task $task/- [x] **Task $task/" backbone/3-TASKS.md && rm -f backbone/3-TASKS.md.bak
git add -A && HARNESS_VERIFY=off git commit -qm "feat: task $task"
python3 -B scripts/harness/lib/harness.py hook deliver-stop < "$DELIVERER_STOP"
echo '{"type":"result","total_cost_usd":0.3,"num_turns":2,"result":"ok"}'
"""
GH_STAND_IN = """#!/bin/sh
printf '%s\\n' "$*" >> "$GH_CALLS"
"""


def patterns(**by_kind):
    """The environment that sets the three settings: by_kind's regexes (rerun, wait, inspect), the others empty."""
    return {"HARNESS_CI_RUNNER_%s" % kind.upper(): by_kind.get(kind, "") for kind in ACTIONS}


def ci_failed(*findings):
    return {"delivery": "ci-failed", "branch": "harness/task-7.1", "base": "main", "pr": PR, "checks": "failed",
            "findings": list(findings), "summary": "s"}


def deliverer_stop(report):
    return {"hook_event_name": "SubagentStop", "agent_type": "deliverer", "stop_hook_active": False,
            "last_assistant_message": final_message(report)}


class DeliverersReport(unittest.TestCase):
    """Task 7.1 is finished and committed on harness/task-7.1, pushed to a bare origin; each test records the
    deliverer's ci-failed report on that commit and asks next."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("runner faults ", HARNESS_DELIVER="on")
        cls.p.command("git", "init", "-q", "--bare", str(cls.p.base / "origin.git"))
        cls.p.command("git", "remote", "add", "origin", str(cls.p.base / "origin.git"))
        cls.p.command("git", "checkout", "-q", "-b", "harness/task-7.1")
        cls.p.add_task("7.1", "Customer search", marker="x")
        cls.p.commit("feat: task 7.1")
        cls.p.command("git", "push", "-q", "-u", "origin", "HEAD")

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def reported(self, *findings):
        self.p.hook("deliver-stop", deliverer_stop(ci_failed(*findings)), check=True)

    def next(self, **by_kind):
        return self.p.json("next", "7.1", "--json", env=patterns(**by_kind))

    def test_a_finding_that_matches_the_rerun_pattern_goes_to_the_user_with_the_action(self):
        self.reported(NO_RUNNER)

        step = self.next(rerun=PATTERN)
        [finding] = step["findings"]
        [*_, event] = self.p.events("deliver")

        self.assertEqual(step["step"], "delivery-failed")
        self.assertEqual(list(finding), ["runner_fault", "recommended"] + list(event["findings_detail"][0]))
        self.assertEqual(finding, dict(NO_RUNNER, runner_fault="rerun", recommended="runner fault: " + ACTIONS["rerun"],
                                       owner="user"))
        self.assertEqual(step["owners"], ["user"])
        self.assertIn("no fix task", step["needed"])
        self.assertIn(ACTIONS["rerun"], step["needed"])
        self.assertNotIn("a fix task for each", step["needed"])
        self.assertEqual((event["findings_detail"], event["owners"]), ([NO_RUNNER], ["implementer"]))

    def test_a_code_defect_stays_a_fix_task_for_its_owner_while_a_pattern_is_set(self):
        self.reported(CODE_DEFECT)

        step = self.next(rerun=PATTERN)

        self.assertEqual((step["step"], step["findings"], step["owners"], step["needed"]),
                         ("delivery-failed", [CODE_DEFECT], ["implementer"], FIX_TASKS))

    def test_with_no_pattern_set_the_answer_is_the_recorded_report(self):
        for name, finding in (("runner fault", NO_RUNNER), ("code defect", CODE_DEFECT)):
            with self.subTest(record=name):
                self.reported(finding)

                step = self.next()

                self.assertEqual((step["step"], step["findings"], step["owners"], step["needed"]),
                                 ("delivery-failed", [finding], ["implementer"], FIX_TASKS))

    def test_a_mixed_report_keeps_the_code_finding_and_hands_the_runner_fault_to_the_user(self):
        self.reported(CODE_DEFECT, NO_RUNNER)

        step = self.next(rerun=PATTERN)
        code, runner = step["findings"]

        self.assertEqual(code, CODE_DEFECT)
        self.assertEqual((runner["runner_fault"], runner["owner"]), ("rerun", "user"))
        self.assertEqual(step["owners"], ["implementer", "user"])
        self.assertIn("a fix task for each code finding", step["needed"])
        self.assertIn("no fix task: " + ACTIONS["rerun"], step["needed"])

    def test_the_most_cautious_kind_whose_pattern_matches_names_the_fault(self):
        cases = (({"rerun": PATTERN}, "rerun"), ({"wait": PATTERN}, "wait"), ({"inspect": PATTERN}, "inspect"),
                 ({"rerun": PATTERN, "wait": PATTERN}, "wait"), ({"rerun": PATTERN, "inspect": PATTERN}, "inspect"),
                 ({"rerun": PATTERN, "wait": PATTERN, "inspect": PATTERN}, "inspect"))
        self.reported(NO_RUNNER)
        for by_kind, kind in cases:
            with self.subTest(set=sorted(by_kind)):
                step = self.next(**by_kind)
                [finding] = step["findings"]

                self.assertEqual((finding["runner_fault"], finding["recommended"]),
                                 (kind, "runner fault: " + ACTIONS[kind]))
                self.assertTrue(step["needed"].endswith("no fix task (the runner failed, not the code): "
                                                        + ACTIONS[kind]), step["needed"])

    def test_needed_carries_the_most_cautious_action_among_the_findings(self):
        self.reported(NO_RUNNER, DISK_FULL)

        step = self.next(rerun=PATTERN, inspect="No space left on device")

        self.assertEqual([f["runner_fault"] for f in step["findings"]], ["rerun", "inspect"])
        self.assertIn(ACTIONS["inspect"], step["needed"])
        self.assertNotIn(ACTIONS["rerun"], step["needed"])

    def test_a_log_quoted_as_a_list_of_lines_is_matched(self):
        self.reported(dict(NO_RUNNER, log=RUNNER_LOG.splitlines()))

        [finding] = self.next(rerun=PATTERN)["findings"]

        self.assertEqual((finding["runner_fault"], finding["log"]), ("rerun", RUNNER_LOG.splitlines()))

    def test_only_the_first_8000_characters_of_a_findings_issue_and_log_are_matched(self):
        before_the_log = len(NO_RUNNER["issue"] + "\n")
        ends_at_the_bound = CHARACTERS_OF_A_FINDING_MATCHED - len(PATTERN) - before_the_log
        cases = (("ends at the bound", ends_at_the_bound, "rerun", ["user"], NO_FIX_TASK + ACTIONS["rerun"]),
                 ("is cut by one character", ends_at_the_bound + 1, None, ["implementer"], FIX_TASKS),
                 ("starts past the bound", CHARACTERS_OF_A_FINDING_MATCHED - before_the_log + 1, None, ["implementer"],
                  FIX_TASKS))
        for name, other_text, fault, owners, needed in cases:
            with self.subTest(pattern=name):
                log = "." * other_text + PATTERN
                self.reported(dict(NO_RUNNER, log=log))

                step = self.next(rerun=PATTERN)
                [finding] = step["findings"]

                self.assertEqual((finding.get("runner_fault"), finding["log"]), (fault, log))
                self.assertEqual((finding["owner"], step["owners"], step["needed"]), (owners[0], owners, needed))

    def test_a_finding_that_is_no_object_is_answered_as_recorded_beside_a_runner_fault(self):
        self.reported("the macOS jobs were cancelled", NO_RUNNER)

        step = self.next(rerun=PATTERN)
        text, runner = step["findings"]

        self.assertEqual(text, "the macOS jobs were cancelled")
        self.assertEqual((runner["runner_fault"], runner["owner"]), ("rerun", "user"))
        self.assertIn("a fix task for each code finding", step["needed"])
        self.assertIn("no fix task: " + ACTIONS["rerun"], step["needed"])

    def test_findings_that_are_no_list_are_answered_as_recorded_while_a_pattern_is_set(self):
        self.p.hook("deliver-stop", deliverer_stop(dict(ci_failed(), findings="no runner assigned")), check=True)

        step = self.next(rerun="no runner")

        self.assertEqual((step["step"], step["findings"], step["owners"], step["needed"]),
                         ("delivery-failed", "no runner assigned", [], FIX_TASKS))

    def test_a_mark_the_deliverer_wrote_on_a_finding_no_pattern_matches_is_dropped(self):
        self.reported(dict(CODE_DEFECT, runner_fault="rerun"))

        step = self.next(rerun=PATTERN)

        self.assertEqual((step["findings"], step["owners"], step["needed"]),
                         ([CODE_DEFECT], ["implementer"], FIX_TASKS))

    def test_a_pattern_that_is_no_regex_or_matches_the_empty_text_matches_nothing(self):
        self.reported(NO_RUNNER)
        for unusable in ("(", "no runner|"):
            with self.subTest(pattern=unusable):
                alone = self.next(inspect=unusable)
                beside_a_usable_one = self.next(inspect=unusable, rerun=PATTERN)

                self.assertEqual((alone["findings"], alone["owners"], alone["needed"]),
                                 ([NO_RUNNER], ["implementer"], FIX_TASKS))
                self.assertEqual([f["runner_fault"] for f in beside_a_usable_one["findings"]], ["rerun"])

    def test_doctor_reports_a_pattern_that_is_no_regex_or_matches_the_empty_text(self):
        accepted = self.p.harness("doctor", check=False, env=patterns(rerun=PATTERN, inspect="No space left")).stdout
        rejected = self.p.harness("doctor", check=False, env=patterns(rerun="(", wait="no runner|")).stdout

        self.assertNotIn("HARNESS_CI_RUNNER_", accepted)
        self.assertIn("HARNESS_CI_RUNNER_RERUN is not a valid regex (", rejected)
        self.assertIn("HARNESS_CI_RUNNER_WAIT matches the empty text", rejected)
        self.assertNotIn("HARNESS_CI_RUNNER_INSPECT", rejected)

    def test_the_deliverer_may_read_the_record_and_the_annotations_of_a_job_that_never_started(self):
        record = self.p.bash("gh run view 47914388394 --json jobs", "deliverer")
        annotations = self.p.bash("gh api repos/{owner}/{repo}/check-runs/81234567890/annotations", "deliverer")

        self.assertEqual(record.returncode, 0, record.stderr)
        self.assertEqual(annotations.returncode, 0, annotations.stderr)

    def test_an_agent_may_not_set_the_patterns(self):
        for key in patterns():
            with self.subTest(key=key):
                edit = self.p.file_tool("Edit", "backbone/harness.conf", agent=None, old_string="HARNESS_AUTONOMY=",
                                        new_string='%s="exit code 1"\nHARNESS_AUTONOMY=' % key)

                self.assertEqual(edit.returncode, 2, edit.stderr)
                self.assertIn("%s may only be changed by the user" % key, edit.stderr)


class TrustedClonesRecord(unittest.TestCase):
    """HARNESS_DELIVER="external": task 7.1 is finished and committed on harness/task-7.1, and the trusted clone
    records its ci-failed report through delivery-record."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("runner faults external ", HARNESS_DELIVER="external")
        cls.p.command("git", "checkout", "-q", "-b", "harness/task-7.1")
        cls.p.add_task("7.1", "Customer search", marker="x")
        cls.p.commit("feat: task 7.1")
        cls.head = cls.p.command("git", "rev-parse", "HEAD").stdout.strip()

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def recorded(self, findings):
        verify = {"range": "main..%s" % self.head, "head": self.head, "exit": 0}
        path = self.p.base / "report.json"
        path.write_text(json.dumps(dict(ci_failed(*findings), head=self.head, verify=verify)))
        self.p.harness("delivery-record", "7.1", str(path))

    def next(self, **by_kind):
        return self.p.json("next", "7.1", "--json", env=patterns(**by_kind))

    def test_a_recorded_finding_that_matches_goes_to_the_user_with_the_action(self):
        self.recorded([CODE_DEFECT, NO_RUNNER])

        step = self.next(wait=PATTERN)
        code, runner = step["findings"]

        self.assertEqual(step["step"], "delivery-failed")
        self.assertEqual(code, CODE_DEFECT)
        self.assertEqual(list(runner)[:2], ["runner_fault", "recommended"])
        self.assertEqual(runner, dict(NO_RUNNER, runner_fault="wait", recommended="runner fault: " + ACTIONS["wait"],
                                      owner="user"))
        self.assertEqual(step["owners"], ["implementer", "user"])
        self.assertIn("no fix task: " + ACTIONS["wait"], step["needed"])

    if given is not None:
        TEXT = st.one_of(st.text(max_size=40), st.just(PATTERN),
                         st.builds("{}{}{}".format, st.text(max_size=10), st.just(PATTERN), st.text(max_size=10)))
        FINDINGS = st.lists(st.fixed_dictionaries({
            "issue": TEXT, "log": st.one_of(TEXT, st.lists(TEXT, max_size=3)),
            "owner": st.sampled_from(("implementer", "tester", "analyst", "user"))}), min_size=1, max_size=3)

        @settings(max_examples=examples(20), deadline=None)
        @given(findings=FINDINGS)
        def test_with_no_pattern_set_next_gives_the_findings_as_recorded_whatever_their_text(self, findings):
            self.recorded(findings)

            step = self.next()

            self.assertEqual((step["findings"], step["owners"], step["needed"]),
                             (findings, sorted({f["owner"] for f in findings}), FIX_TASKS))

        @settings(max_examples=examples(20), deadline=None)
        @given(findings=FINDINGS)
        def test_a_finding_is_marked_exactly_when_the_pattern_occurs_in_its_issue_or_its_log(self, findings):
            quoted = [[f["issue"]] + (f["log"] if isinstance(f["log"], list) else [f["log"]]) for f in findings]
            self.recorded(findings)

            step = self.next(rerun=PATTERN)

            self.assertEqual([f.get("runner_fault") == "rerun" for f in step["findings"]],
                             [any(PATTERN in text for text in texts) for texts in quoted])


class Runner(unittest.TestCase):
    """harness.py run drives a judged task with a stand-in session that finishes and commits it, then stops its
    deliverer with a ci-failed report, as a real session's deliverer does."""

    def parked(self, finding, **by_kind):
        """What run leaves behind for task 7.1: (its open escalation, the gh calls made during the run)."""
        p = Project("runner faults run ", HARNESS_DELIVER="on")
        try:
            p.command("git", "init", "-q", "--bare", str(p.base / "origin.git"))
            p.command("git", "remote", "add", "origin", str(p.base / "origin.git"))
            p.command("git", "checkout", "-q", "-b", "harness/task-7.1")
            p.judged_task("7.1")
            p.commit("feat: customer search, judged")
            (p.base / "deliverer-stop.json").write_text(json.dumps(deliverer_stop(ci_failed(finding))))
            (p.base / "bin").mkdir()
            (p.base / "bin/gh").write_text(GH_STAND_IN)
            (p.base / "bin/gh").chmod(0o755)
            env = p.trust_agent("deliver.sh", DELIVERING_AGENT, HARNESS_VERIFY="block",
                                DELIVERER_STOP=str(p.base / "deliverer-stop.json"), GH_CALLS=str(p.base / "gh-calls"),
                                PATH=str(p.base / "bin") + os.pathsep + p.env["PATH"], **patterns(**by_kind))

            run = p.harness("run", "--only", "7.1", check=False, env=env)
            entries = [e for e in p.json("escalations", "--json")["escalations"] if e["task"] == "7.1"]
            gh_calls = (p.base / "gh-calls").read_text().splitlines() if (p.base / "gh-calls").exists() else []
        finally:
            p.cleanup()
        self.assertEqual(len(entries), 1, run.stdout + run.stderr)
        return entries[0], gh_calls

    def test_a_runner_fault_parks_the_task_as_a_tool_timeout_with_the_action_and_reruns_nothing(self):
        entry, gh_calls = self.parked(NO_RUNNER, rerun=PATTERN)

        self.assertEqual((entry["kind"], entry["class"]), ("runner", "tool_timeout"))
        self.assertIn('delivery failed (ci-failed): [{"runner_fault": "rerun"', entry["reason"])
        self.assertIn("no fix task", entry["needed"])
        self.assertIn(ACTIONS["rerun"], entry["needed"])
        self.assertEqual(gh_calls, [])

    def test_a_code_defect_parks_the_task_as_a_failed_test_while_a_pattern_is_set(self):
        entry, gh_calls = self.parked(CODE_DEFECT, rerun=PATTERN)

        self.assertEqual((entry["kind"], entry["class"], entry["needed"]), ("runner", "failed_test", FIX_TASKS))
        self.assertEqual(gh_calls, [])


if __name__ == "__main__":
    unittest.main()
