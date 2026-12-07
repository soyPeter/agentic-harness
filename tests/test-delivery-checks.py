"""Delivery waits for the checks of the workflows a pull request runs.

GitHub registers a workflow's checks some seconds after the push, so `gh pr checks` right after `gh pr create` says
"no checks reported". A deliverer that took that for "no checks configured" reported `delivered` with
`checks: "none"`, and a red CI would have gone unnoticed. The deliver-stop hook and `delivery-record` refuse that
report while a workflow in the delivered commit runs on every pull request, and `next` doesn't count a refused report
the deliverer insisted on as done.
"""
import json
import unittest

from factory_fixture import Project, final_message

INSTALLED = ".github/workflows/harness-verify.yml"
PR = "https://github.com/o/r/pull/1"
JOBS = "jobs:\n  ci:\n    runs-on: ubuntu-latest\n    steps:\n      - run: 'true'\n"
# branch -> (file in .github/workflows/, its text): workflows that run on every push to a pull request's branch.
RUNS_ON_PULL_REQUESTS = {
    "scalar": ("ci.yml", "name: ci\non: pull_request\n" + JOBS),
    "flow-list": ("ci.yml", "on: [workflow_dispatch, pull_request]\n" + JOBS),
    "block-list": ("ci.yml", "on:\n  - workflow_dispatch\n  - pull_request\n" + JOBS),
    "block-mapping": ("ci.yml", "on:\n  workflow_dispatch:\n  pull_request:\n    types:\n      - labeled\n"
                                "      - synchronize\n" + JOBS),
    "quoted-key-flow-types": ("ci.yml", "\"on\":  # triggers\n  pull_request: {types: [opened]}\n" + JOBS),
    "pull-request-target": ("ci.yml", "on:\n  pull_request_target:\n" + JOBS),
    "unfiltered-push": ("ci.yml", "on:\n  push:\n  workflow_dispatch:\n" + JOBS),
    "yaml-extension": ("ci.yaml", "on: pull_request\n" + JOBS),
}
# branch -> (file in .github/workflows/, its text): workflows that don't.
SKIPS_PULL_REQUESTS = {
    "push-to-main-only": ("ci.yml", "on:\n  push:\n    branches: [main]\n" + JOBS),
    "paths-filter": ("ci.yml", "on:\n  pull_request:\n    paths:\n      - 'src/**'\n" + JOBS),
    "labeled-only": ("ci.yml", "on:\n  pull_request:\n    types: [labeled]\n" + JOBS),
    "subfolder": ("nested/ci.yml", "on: pull_request\n" + JOBS),
    "commented-out": ("ci.yml", "# on: pull_request\non:\n  workflow_dispatch:\n" + JOBS),
    "no-on-key": ("ci.yml", "name: ci\n" + JOBS),
}


def delivery(**report):
    return dict(dict(delivery="delivered", branch="harness/task-7.1", base="main", pr=PR, checks="none", findings=[],
                     summary="s"), **report)


class DeliverStop(unittest.TestCase):
    """Task 7.1 is finished and committed on harness/task-7.1, pushed to a bare origin with the workflows the installer
    writes (harness-verify.yml, and the seeded harness-judge.yml)."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("delivery checks ", HARNESS_DELIVER="on")
        cls.p.command("git", "init", "-q", "--bare", str(cls.p.base / "origin.git"))
        cls.p.command("git", "remote", "add", "origin", str(cls.p.base / "origin.git"))
        cls.p.command("git", "checkout", "-q", "-b", "harness/task-7.1")
        cls.p.add_task("7.1", "Customer search", marker="x")
        cls.p.commit("feat: task 7.1")
        cls.p.command("git", "push", "-q", "-u", "origin", "HEAD")
        cls.task_head = cls.p.command("git", "rev-parse", "HEAD").stdout.strip()

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def setUp(self):
        self.p.command("git", "checkout", "-q", "harness/task-7.1")

    def stop(self, report, stop_hook_active=False):
        return self.p.hook("deliver-stop", {"hook_event_name": "SubagentStop", "agent_type": "deliverer",
                                            "stop_hook_active": stop_hook_active,
                                            "last_assistant_message": final_message(report)})

    def pushed_branch(self, branch, workflows):
        """A branch off the task's commit whose .github/workflows/ holds only workflows (file -> text), committed and
        pushed; its head."""
        self.p.command("git", "checkout", "-q", "-b", branch, self.task_head)
        self.p.command("git", "rm", "-rq", ".github/workflows")
        for name, text in workflows.items():
            self.p.write(".github/workflows/" + name, text)
        self.p.commit("ci: %s" % branch)
        self.p.command("git", "push", "-q", "-u", "origin", "HEAD")
        return self.p.command("git", "rev-parse", "HEAD").stdout.strip()

    def test_delivered_with_no_checks_right_after_the_pr_is_refused_while_harness_verify_runs(self):
        stop = self.stop(delivery(checks="none"))

        self.assertEqual(stop.returncode, 2, stop.stderr)
        self.assertIn('checks is "none", but ', stop.stderr)
        self.assertIn(INSTALLED, stop.stderr)
        self.assertIn("gh pr checks --watch --fail-fast again", stop.stderr)

    def test_a_refused_report_insisted_on_is_logged_and_next_sends_the_task_back_to_the_deliverer(self):
        stop = self.stop(delivery(checks="none"), stop_hook_active=True)
        [*_, event] = self.p.events("deliver")
        step = self.p.json("next", "7.1", "--json")

        self.assertEqual(stop.returncode, 0, stop.stderr)
        self.assertEqual((event["delivery"], event["head"]), ("delivered", self.task_head))
        self.assertIn(INSTALLED, " ".join(event["problems"]))
        self.assertEqual((step["step"], step["role"], step["head"]), ("deliver", "deliverer", self.task_head[:12]))
        self.assertIn("the last delivery report was refused", step["needed"])
        self.assertIn(INSTALLED, step["needed"])

    def test_delivered_once_the_checks_passed_is_accepted_and_the_task_is_done(self):
        stop = self.stop(delivery(checks="passed"))
        [*_, event] = self.p.events("deliver")
        step = self.p.json("next", "7.1", "--json")

        self.assertEqual(stop.returncode, 0, stop.stderr)
        self.assertEqual((event["checks"], event["problems"]), ("passed", None))
        self.assertEqual((step["step"], step["pr"]), ("done", PR))

    def test_delivered_with_no_checks_is_accepted_in_a_repository_without_workflows(self):
        head = self.pushed_branch("no-workflows", {})

        stop = self.stop(delivery(branch="no-workflows", checks="none"))
        [*_, event] = self.p.events("deliver")
        step = self.p.json("next", "7.1", "--json")

        self.assertEqual(stop.returncode, 0, stop.stderr)
        self.assertEqual((event["head"], event["checks"], event["problems"]), (head, "none", None))
        self.assertEqual(step["step"], "done")

    def test_every_form_of_a_trigger_that_runs_on_every_pull_request_refuses_no_checks(self):
        for branch, (name, text) in RUNS_ON_PULL_REQUESTS.items():
            with self.subTest(workflow=branch):
                self.pushed_branch(branch, {name: text})

                stop = self.stop(delivery(branch=branch, checks="none"))

                self.assertEqual(stop.returncode, 2, stop.stderr)
                self.assertIn('checks is "none", but .github/workflows/%s runs on every pull request' % name,
                              stop.stderr)

    def test_a_workflow_that_skips_some_pull_requests_lets_no_checks_through(self):
        for branch, (name, text) in SKIPS_PULL_REQUESTS.items():
            with self.subTest(workflow=branch):
                head = self.pushed_branch(branch, {name: text})

                stop = self.stop(delivery(branch=branch, checks="none"))
                [*_, event] = self.p.events("deliver")

                self.assertEqual(stop.returncode, 0, stop.stderr)
                self.assertEqual((event["head"], event["problems"]), (head, None))

    def test_the_deliverer_may_wait_and_list_the_pushed_commits_workflows(self):
        wait = self.p.bash("sleep 15", "deliverer")
        listing = self.p.bash("git ls-tree --name-only HEAD .github/workflows/", "deliverer")

        self.assertEqual(wait.returncode, 0, wait.stderr)
        self.assertEqual(listing.returncode, 0, listing.stderr)


class ExternalRecord(unittest.TestCase):
    """HARNESS_DELIVER="external": task 7.1 is finished and committed on harness/task-7.1, with the workflows the
    installer writes; the trusted clone reports through delivery-record."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("delivery checks external ", HARNESS_DELIVER="external")
        cls.p.command("git", "checkout", "-q", "-b", "harness/task-7.1")
        cls.p.add_task("7.1", "Customer search", marker="x")
        cls.p.commit("feat: task 7.1")

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def setUp(self):
        self.p.command("git", "checkout", "-q", "harness/task-7.1")

    def record(self):
        head = self.p.command("git", "rev-parse", "HEAD").stdout.strip()
        path = self.p.base / "report.json"
        path.write_text(json.dumps(delivery(head=head, verify={"range": "main..%s" % head, "head": head, "exit": 0})))
        return self.p.harness("delivery-record", "7.1", str(path), check=False)

    def test_delivery_record_refuses_no_checks_while_harness_verify_runs_on_every_pull_request(self):
        before = len(self.p.events("deliver"))

        result = self.record()

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('checks is "none", but ', result.stdout)
        self.assertIn(INSTALLED, result.stdout)
        self.assertEqual(len(self.p.events("deliver")), before)

    def test_delivery_record_records_no_checks_without_workflows(self):
        self.p.command("git", "checkout", "-q", "-b", "no-workflows")
        self.p.command("git", "rm", "-rq", ".github/workflows")
        self.p.commit("ci: no workflows")

        result = self.record()
        [*_, event] = self.p.events("deliver")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((event["via"], event["delivery"], event["checks"]), ("external", "delivered", "none"))


if __name__ == "__main__":
    unittest.main()
