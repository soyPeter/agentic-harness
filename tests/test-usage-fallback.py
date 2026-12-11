"""A judge or review round that ends at a model usage limit runs again on another model family, or is escalated.

The Orca coordinator sees a judge or reviewer worker fail with its CLI's usage-limit notice and starts the step again
on an installed agent of another family: never the family that built the change, never a family
HARNESS_AGENT_FAMILIES does not name. With none it escalates the task. In a session the harness does not launch, the
role agent's stop hook logs the notice and `next` names the families that may run the round. Each judge and review
verdict records the agent CLI and family that ran it (`ran_on`), and the receipt shows them.

A rate limit, a timeout and a recorded verdict that only mentions a limit are not usage limits.
"""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sys
import unittest

from factory_fixture import Project, final_message

ROOT = Path(__file__).resolve().parents[1]
CODEX_HIT = "You've hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), or try again at 9:41 PM."
CODEX_REACHED = "Usage limit reached. You've reached your usage limit."
CLAUDE_HIT = "You've hit your limit · resets 7pm (Europe/Madrid)"
# One short final message per notice the harness knows.
NOTICES = ("Usage limit reached.", "You've hit your limit", "You've reached your usage limit",
           "You've hit your session limit", "You've reached your weekly limit", "You've hit your 5-hour limit",
           "error code: usage_limit_reached", "usage_limit_exceeded", "insufficient_quota", "quota_exceeded",
           "You exceeded your current quota, please check your plan and billing details",
           "You're out of extra usage", "You're out of credits.", "Your credit balance is too low to access the API")
NOT_USAGE_LIMITS = ("API Error: 429 rate_limit_error", "Overloaded", "Request timed out")
THREE_FAMILIES = "claude=anthropic codex=openai opencode=google"
TWO_FAMILIES = "claude=anthropic codex=openai"
THREE_CLIS = ("claude", "codex", "opencode")
CLAUDE = {"agent": "claude", "family": "anthropic"}
CODEX = {"agent": "codex", "family": "openai"}
OPENCODE = {"agent": "opencode", "family": "google"}
JUDGE_ON_CODEX = "default=claude,judge=codex"
JUDGE_SUMMARY = "the judge's last round ended at a usage limit on openai (codex)"
USER_DECIDES = ("The user decides: wait for the limit to reset, or install another family and declare it in "
                "HARNESS_AGENT_FAMILIES.")
FAMILIES_LINE = 'HARNESS_AGENT_FAMILIES="claude=anthropic codex=openai"'
# The fixture turns verification off for its own commits; harness.py orca refuses to run without it.
AUTONOMOUS = {"HARNESS_AUTONOMY": "autonomous", "HARNESS_VERIFY": "block"}


def tools_path(base, installed):
    """A PATH that holds a stand-in for each agent CLI in installed, and none of the machine's own agent CLIs."""
    folder = base / "bin"
    folder.mkdir(parents=True)
    scripts = {name: "#!/bin/sh\nexit 0\n" for name in installed}
    for name, real in (("python3", sys.executable), ("git", shutil.which("git"))):
        scripts[name] = "#!/bin/sh\nexec %s \"$@\"\n" % shlex.quote(real)
    for name, text in scripts.items():
        (folder / name).write_text(text)
        (folder / name).chmod(0o755)
    return os.pathsep.join([str(folder), "/usr/bin", "/bin", "/usr/sbin", "/sbin"])


def built_task(p, task):
    """task at the judge step: its spec approved by the user, [WIP], the code and its test written and staged."""
    spec = "backbone/specs/%s.md" % task
    p.write(spec, p.spec_text(task))
    p.add_task(task, "Customer search")
    p.grill_pass(task)
    p.write(spec, p.read(spec) + "Approved-by: Ana (2026-11-01)\n")
    p.set_marker(task, "WIP")
    p.write("src/search.py", "def search(names, q):  # AC-%s-1\n    return [n for n in names if q.lower() in "
                             "n.lower()]\n" % task)
    p.write("tests/test_search.py", "def test_contains():  # AC-%s-1\n    assert True\n" % task)
    p.command("git", "add", "src/search.py", "tests/test_search.py")


def change_code(p):
    p.write("src/search.py", p.read("src/search.py") + "# changed\n")
    p.command("git", "add", "src/search.py")


def failing(**rule):
    """FAKE_ORCA_FAIL for one rule: the worker of rule's step (and agent) fails with rule's text."""
    return json.dumps([rule])


def run_orca(p, task, agents, **env):
    """harness.py orca on task in p's checkout, with tests/fake-orca.py as Orca: (the result, the fake's state)."""
    orca = p.base / "fake-orca.py"
    shutil.copy2(str(ROOT / "tests/fake-orca.py"), str(orca))
    state = p.base / "orca-state.json"
    settings = dict(AUTONOMOUS, HARNESS_ORCA_BIN=str(orca), HARNESS_ORCA_LAUNCH_WAIT="0",
                    HARNESS_ORCA_RETRY_WAIT="0", FAKE_ORCA_STATE=str(state),
                    FAKE_ORCA_WT=str(p.base / "orca-worktrees"), FAKE_ORCA_FROM="1")
    result = p.harness("orca", "--here", "--tasks", task, "--agents", agents, "--wait-ms", "10", check=False,
                       env=dict(settings, **env))
    return result, json.loads(state.read_text()) if state.exists() else {}


def workers(state):
    """(step, agent CLI) of each worker the coordinator started, in order."""
    def cli(agent):
        launched = re.match(r"term_launched_(\d+)$", agent)
        return state["terminals"][int(launched.group(1)) - 1].split()[0] if launched else agent
    steps = [re.match(r'Harness step for task \S+ \("[^"]*"\): (\w+)\.', spec).group(1)
             for spec in state.get("specs", [])]
    return list(zip(steps, [cli(agent) for agent in state.get("agents", [])]))


def stop(p, hook, role, message, cli=None, env=None):
    """The role agent's stop hook as agent CLI cli runs it (None: no --from, the default CLI)."""
    data = {"hook_event_name": "SubagentStop", "agent_type": role, "stop_hook_active": False,
            "last_assistant_message": message}
    source = ("--from", cli) if cli else ()
    return p.harness("hook", *source, hook, input=json.dumps(data), check=False, env=env)


def judge_stop(p, message, cli="codex", env=None):
    return stop(p, "judge-stop", "judge", message, cli, env)


def review_stop(p, message, cli=None):
    return stop(p, "review-stop", "reviewer", message, cli)


def judge_report(task, verdict, issue=None):
    return final_message({"verdict": verdict, "task": task, "summary": "s",
                          "findings": [{"severity": "major", "issue": issue}] if issue else [],
                          "criteria": [{"id": "AC-%s-1" % task, "met": verdict == "pass",
                                        "evidence": "src/search.py:2", "tests": ["test_contains"]}],
                          "tests": {"command": "true", "result": "passed"}})


def review_report(task, lens):
    return final_message({"task": task, "lens": lens, "verdict": "pass", "findings": [], "summary": "s"})


def judge_history(p, task):
    return json.loads(p.read("backbone/.verdicts/%s.judge.json" % task))["history"]


def task_line(p, task):
    return next(line for line in p.read("backbone/3-TASKS.md").splitlines() if "**Task %s:" % task in line)


class UsageFallback(unittest.TestCase):
    def project(self, installed=THREE_CLIS, **env):
        """A project whose PATH holds only the installed agent CLIs."""
        p = Project("usage fallback ", **env)
        self.addCleanup(p.cleanup)
        p.env["PATH"] = tools_path(p.base, installed)
        return p

    def judge_project(self, installed=THREE_CLIS, **env):
        """Task 7.1 at the judge step, with three families declared."""
        p = self.project(installed, **dict(dict(HARNESS_AGENT_FAMILIES=THREE_FAMILIES), **env))
        built_task(p, "7.1")
        return p


class Coordinator(UsageFallback):
    """harness.py orca drives task 7.1, and Orca reports a worker that failed."""

    def test_a_judge_out_of_usage_runs_again_on_another_family_which_judges_the_rest_of_the_task(self):
        p = self.judge_project()

        result, state = run_orca(p, "7.1", JUDGE_ON_CODEX, HARNESS_ORCA_LAUNCH="",
                                 FAKE_ORCA_FAIL=failing(step="judge", agent="codex", via="status", text=CODEX_HIT))
        limits, fallbacks = p.events("usage-limit"), p.events("round-fallback")
        receipt = p.json("receipt", "7.1", "--json")
        receipt_text = p.harness("receipt", "7.1").stdout

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("task 7.1: done", result.stdout)
        self.assertEqual(workers(state), [("judge", "codex"), ("judge", "opencode"), ("diagnose", "claude"),
                                          ("fix", "claude"), ("judge", "opencode"), ("finish", "claude")])
        self.assertEqual([(e["task"], e["role"], e["step"], e["agent"], e["family"]) for e in limits],
                         [("7.1", "judge", "judge", "codex", "openai")])
        self.assertIn("hit your usage limit", limits[0]["error"])
        self.assertEqual([(e["task"], e["role"], e["from"], e["to"], e["family"]) for e in fallbacks],
                         [("7.1", "judge", "codex", "opencode", "google")])
        self.assertEqual((judge_history(p, "7.1")[-1]["verdict"], judge_history(p, "7.1")[-1]["ran_on"]),
                         ("pass", OPENCODE))
        self.assertEqual(receipt["judged_by"], OPENCODE)
        self.assertIn("judge pass run on google (opencode)", receipt_text)

    def test_a_judge_that_reports_failed_with_the_notice_runs_again_on_another_family(self):
        p = self.judge_project()

        result, state = run_orca(p, "7.1", JUDGE_ON_CODEX, HARNESS_ORCA_LAUNCH="", FAKE_ORCA_JUDGE_PASSES="1",
                                 FAKE_ORCA_FAIL=failing(step="judge", agent="codex", via="done", text=CODEX_REACHED))

        self.assertIn("task 7.1: done", result.stdout, result.stdout + result.stderr)
        self.assertEqual(workers(state), [("judge", "codex"), ("judge", "opencode"), ("finish", "claude")])
        self.assertEqual([(e["agent"], e["family"]) for e in p.events("usage-limit")], [("codex", "openai")])
        self.assertEqual([(e["from"], e["to"]) for e in p.events("round-fallback")], [("codex", "opencode")])

    def test_a_reviewer_out_of_usage_runs_again_on_another_family_opened_with_its_launch_command(self):
        p = self.project(("claude", "codex"), HARNESS_REVIEW="on")
        p.judged_task("7.1")

        result, state = run_orca(p, "7.1", "default=claude", FAKE_ORCA_REVIEW="1",
                                 FAKE_ORCA_FAIL=failing(step="review", agent="claude", via="terminal",
                                                        text=CLAUDE_HIT))
        reviews = json.loads(p.read("backbone/.verdicts/7.1.review.json"))["history"]
        receipt = p.json("receipt", "7.1", "--json")
        receipt_text = p.harness("receipt", "7.1").stdout

        self.assertIn("task 7.1: done", result.stdout, result.stdout + result.stderr)
        self.assertEqual(workers(state), [("review", "claude"), ("review", "codex"), ("finish", "claude")])
        self.assertEqual(state["terminals"][0].split(" -c ")[0], "codex --dangerously-bypass-hook-trust")
        self.assertEqual([(e["role"], e["agent"], e["family"]) for e in p.events("usage-limit")],
                         [("reviewer", "claude", "anthropic")])
        self.assertEqual([(e["role"], e["to"], e["family"]) for e in p.events("round-fallback")],
                         [("reviewer", "codex", "openai")])
        self.assertEqual({e["lens"]: e["ran_on"] for e in reviews},
                         {"correctness": CODEX, "structure": CODEX, "lean": CODEX})
        self.assertEqual(receipt["reviewed_by"], {"correctness": CODEX, "structure": CODEX, "lean": CODEX})
        self.assertEqual(receipt["judged_by"], CLAUDE)
        self.assertIn("reviews: correctness openai (codex), structure openai (codex), lean openai (codex)",
                      receipt_text)

    def test_a_judge_out_of_usage_is_escalated_when_no_other_family_may_run_the_round(self):
        p = self.judge_project(("claude", "codex"))

        result, state = run_orca(p, "7.1", JUDGE_ON_CODEX, HARNESS_ORCA_LAUNCH="",
                                 FAKE_ORCA_FAIL=failing(step="judge", agent="codex", via="status", text=CODEX_HIT))
        escalations = p.read("backbone/escalations.md")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("escalated", result.stdout)
        self.assertEqual(workers(state), [("judge", "codex")])
        self.assertIn("usage limit", escalations)
        self.assertIn("anthropic (claude) built this change", escalations)
        self.assertIn("google (opencode) is not installed", escalations)
        self.assertIn("Class: permission_denied", escalations)
        self.assertIn("install another family and declare it in HARNESS_AGENT_FAMILIES", escalations)
        self.assertIn("BLOCKED", task_line(p, "7.1"))
        self.assertEqual(len(p.events("usage-limit")), 1)
        self.assertEqual(p.events("round-fallback"), [])

    def test_a_recorded_failing_verdict_that_mentions_a_limit_is_not_a_usage_limit(self):
        p = self.judge_project()

        result, state = run_orca(
            p, "7.1", JUDGE_ON_CODEX, HARNESS_ORCA_LAUNCH="",
            FAKE_ORCA_FINDING="the client reports usage limit reached before the quota is used up",
            FAKE_ORCA_FAIL=failing(step="judge", agent="codex", via="done", play=True, once=True,
                                   text="FAILED: usage limit reached too early, see the findings"))

        self.assertIn("task 7.1: done", result.stdout, result.stdout + result.stderr)
        self.assertEqual(workers(state), [("judge", "codex"), ("diagnose", "claude"), ("fix", "claude"),
                                          ("judge", "codex"), ("finish", "claude")])
        self.assertEqual(p.events("usage-limit") + p.events("round-fallback"), [])

    def test_another_failure_keeps_the_one_retry_on_the_same_agent(self):
        for text in ("startup timed out",
                     "API Error: 429 rate_limit_error: this request would exceed your rate limit"):
            with self.subTest(failure=text):
                p = self.judge_project()

                result, state = run_orca(p, "7.1", JUDGE_ON_CODEX, HARNESS_ORCA_LAUNCH="", FAKE_ORCA_JUDGE_PASSES="1",
                                         FAKE_ORCA_FAIL=failing(step="judge", agent="codex", via="status", once=True,
                                                                text=text))

                self.assertIn("task 7.1: done", result.stdout, result.stdout + result.stderr)
                self.assertEqual(workers(state), [("judge", "codex"), ("judge", "codex"), ("finish", "claude")])
                self.assertEqual([e["failure_class"] for e in p.events("orca-retry")], ["tool_timeout"])
                self.assertEqual(p.events("usage-limit"), [])


class NextAfterTheJudgesNotice(unittest.TestCase):
    """Task 7.1 is at the judge step, and the judge on codex stopped with only its usage-limit notice. Three families
    are declared and installed; each test asks `next` in its own environment."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("usage fallback next ", HARNESS_AGENT_FAMILIES=THREE_FAMILIES)
        cls.p.env["PATH"] = tools_path(cls.p.base, THREE_CLIS)
        built_task(cls.p, "7.1")
        cls.stopped = judge_stop(cls.p, CODEX_HIT)

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def next(self, **env):
        return self.p.json("next", "7.1", "--json", env=env)

    def installed(self, name, *clis):
        """A PATH (in its own folder name) that holds only clis."""
        return tools_path(self.p.base / name, clis)

    def test_the_stop_is_let_through_and_logged_as_a_usage_limit(self):
        [event] = self.p.events("usage-limit")
        message = json.loads(self.stopped.stdout)["systemMessage"]

        self.assertEqual(self.stopped.returncode, 0, self.stopped.stderr)
        self.assertIn("usage limit on openai (codex)", message)
        self.assertIn("harness.py next 7.1", message)
        self.assertEqual((event["task"], event["role"], event["agent"], event["family"]),
                         ("7.1", "judge", "codex", "openai"))
        self.assertIn("hit your usage limit", event["error"])

    def test_next_names_the_families_that_may_run_the_round_again(self):
        needed = JUDGE_SUMMARY + (": run this round again on another model family. Installed and allowed: "
                                  "google (opencode).")

        step = self.next()
        plain = self.p.harness("next", "7.1").stdout.splitlines()

        self.assertEqual(step["step"], "judge")
        self.assertEqual((step["usage_limit"]["agent"], step["usage_limit"]["family"]), ("codex", "openai"))
        self.assertRegex(step["usage_limit"]["at"], r"^\d{4}-\d{2}-\d{2}T")
        self.assertIn("hit your usage limit", step["usage_limit"]["error"])
        self.assertEqual(step["retry_on"], [OPENCODE])
        self.assertEqual(step["needed"], needed)
        self.assertEqual(plain[1], "  " + needed)

    def test_a_family_that_is_not_installed_may_not_run_it(self):
        step = self.next(PATH=self.installed("two", "claude", "codex"))

        self.assertEqual(step["retry_on"], [])
        self.assertEqual(step["needed"], JUDGE_SUMMARY + ". No other family may run it: anthropic (claude) built this "
                                         "change; google (opencode) is not installed. " + USER_DECIDES)

    def test_the_family_that_built_the_change_may_not_run_it(self):
        step = self.next(HARNESS_AGENT_FAMILIES=TWO_FAMILIES)

        self.assertEqual(step["retry_on"], [])
        self.assertEqual(step["needed"], JUDGE_SUMMARY + ". No other family may run it: anthropic (claude) built this "
                                         "change. " + USER_DECIDES)

    def test_another_cli_of_the_family_that_ran_out_is_not_another_family(self):
        step = self.next(HARNESS_AGENT_FAMILIES="claude=anthropic codex=openai gpt=openai opencode=google",
                         PATH=self.installed("four", "claude", "codex", "gpt", "opencode"))

        self.assertEqual(step["retry_on"], [OPENCODE])

    def test_an_agent_declared_with_an_empty_family_may_not_run_it(self):
        step = self.next(HARNESS_AGENT_FAMILIES="claude=anthropic codex=openai opencode=")

        self.assertEqual(step["retry_on"], [])
        self.assertEqual(step["needed"], JUDGE_SUMMARY + ". No other family may run it: anthropic (claude) built this "
                                         "change. " + USER_DECIDES)

    def test_no_family_may_run_it_when_the_builders_family_is_not_declared(self):
        step = self.next(HARNESS_ORCA_AGENTS="default=opencode", HARNESS_AGENT_FAMILIES=TWO_FAMILIES)

        self.assertEqual(step["retry_on"], [])
        self.assertIn("opencode built this change and has no family in HARNESS_AGENT_FAMILIES", step["needed"])

    def test_no_family_may_run_it_when_only_the_one_that_ran_out_is_declared(self):
        step = self.next(HARNESS_AGENT_FAMILIES="codex=openai")

        self.assertEqual(step["retry_on"], [])
        self.assertIn("no other family is configured in HARNESS_AGENT_FAMILIES", step["needed"])


class NoticeAndVerdict(UsageFallback):
    """`next` names a usage limit only until a verdict of that kind is recorded."""

    def test_next_no_longer_names_the_limit_after_a_verdict_is_recorded(self):
        p = self.judge_project(HARNESS_DEBUGGER="off")
        judge_stop(p, CODEX_HIT)
        judge_stop(p, judge_report("7.1", "fail"))
        change_code(p)

        step = p.json("next", "7.1", "--json")
        plain = p.harness("next", "7.1").stdout

        self.assertEqual((step["step"], step["usage_limit"], step["retry_on"], step["needed"]),
                         ("judge", None, [], None))
        self.assertNotIn("usage limit", plain)

    def test_a_notice_after_a_verdict_is_named_even_within_the_same_second(self):
        p = self.judge_project(HARNESS_DEBUGGER="off")
        judge_stop(p, judge_report("7.1", "fail"))
        change_code(p)
        judge_stop(p, CODEX_HIT)

        step = p.json("next", "7.1", "--json")

        self.assertEqual(step["step"], "judge")
        self.assertEqual((step["usage_limit"]["agent"], step["retry_on"]), ("codex", [OPENCODE]))

    def test_a_later_verdict_this_checkouts_event_log_does_not_hold_ends_the_notice(self):
        p = self.judge_project()
        judge_stop(p, CODEX_HIT)
        p.write("backbone/.verdicts/7.1.judge.json", json.dumps({"task": "7.1", "kind": "judge", "history": [
            {"verdict": "fail", "fingerprint": "recorded-in-another-clone", "at": "2999-01-01T00:00:00+0000"}]}))

        step = p.json("next", "7.1", "--json")

        self.assertEqual((step["step"], step["usage_limit"], step["retry_on"]), ("judge", None, []))


class NotAUsageLimitStop(unittest.TestCase):
    """Task 7.1 is at the judge step; none of these final messages is a round that ended at a usage limit."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("usage fallback other stops ", HARNESS_AGENT_FAMILIES=THREE_FAMILIES)
        built_task(cls.p, "7.1")

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def test_a_long_message_that_mentions_a_limit_is_still_asked_for_its_verdict(self):
        message = "I could not finish judging task 7.1. " + "The client reports usage limit reached too early. " * 8

        stopped = judge_stop(self.p, message)

        self.assertGreater(len(message), 400)
        self.assertEqual(stopped.returncode, 2, stopped.stdout)
        self.assertIn("End your final message with the verdict JSON", stopped.stderr)
        self.assertEqual(self.p.events("usage-limit"), [])

    def test_a_verdict_whose_finding_mentions_a_limit_is_recorded(self):
        stopped = judge_stop(self.p, judge_report("7.1", "fail", issue="the client says usage limit reached"))

        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertEqual(judge_history(self.p, "7.1")[-1]["verdict"], "fail")
        self.assertEqual(self.p.events("usage-limit"), [])

    def test_a_rate_limit_an_overloaded_api_and_a_timeout_are_still_asked_for_a_verdict(self):
        for message in NOT_USAGE_LIMITS:
            with self.subTest(message=message):
                stopped = judge_stop(self.p, message)

                self.assertEqual(stopped.returncode, 2, stopped.stdout)
                self.assertEqual(self.p.events("usage-limit"), [])


class StopHooks(UsageFallback):
    def test_every_notice_the_harness_knows_lets_the_judge_stop_and_is_logged(self):
        p = self.judge_project()
        for count, notice in enumerate(NOTICES, start=1):
            with self.subTest(notice=notice):
                stopped = judge_stop(p, notice)

                self.assertEqual(stopped.returncode, 0, stopped.stderr)
                self.assertEqual(len(p.events("usage-limit")), count)

    def test_a_reviewer_that_stops_at_the_notice_is_logged_and_next_names_the_other_family(self):
        p = self.project(("claude", "codex"), HARNESS_REVIEW="on", HARNESS_AGENT_FAMILIES=THREE_FAMILIES)
        p.judged_task("7.1")

        stopped = review_stop(p, CLAUDE_HIT, cli="claude")
        [event] = p.events("usage-limit")
        step = p.json("next", "7.1", "--json")

        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertIn("the reviewer's round ended at a usage limit on anthropic (claude)",
                      json.loads(stopped.stdout)["systemMessage"])
        self.assertEqual((event["task"], event["role"], event["agent"], event["family"]),
                         ("7.1", "reviewer", "claude", "anthropic"))
        self.assertEqual((step["step"], step["usage_limit"]["agent"]), ("review", "claude"))
        self.assertEqual(step["retry_on"], [CODEX])
        self.assertIn("the reviewer's last round ended at a usage limit on anthropic (claude)", step["needed"])


class RanOn(UsageFallback):
    """Each judge and review verdict records the agent CLI that ran the round and its declared family."""

    def test_the_receipt_names_who_ran_the_judge_pass_and_each_review(self):
        p = self.project(HARNESS_REVIEW="on")
        built_task(p, "7.1")
        judge_stop(p, judge_report("7.1", "pass"), cli="codex")
        review_stop(p, review_report("7.1", "correctness"), cli="codex")
        review_stop(p, review_report("7.1", "structure"))
        review_stop(p, review_report("7.1", "lean"))

        receipt = p.json("receipt", "7.1", "--json")
        receipt_text = p.harness("receipt", "7.1").stdout

        self.assertEqual(receipt["judged_by"], CODEX)
        self.assertEqual(receipt["reviewed_by"], {"correctness": CODEX, "structure": CLAUDE, "lean": CLAUDE})
        self.assertIn("  - judge pass run on openai (codex); reviews: correctness openai (codex), structure anthropic "
                      "(claude), lean anthropic (claude)", receipt_text)
        self.assertEqual([e["family"] for e in p.events("verdict") if e["agent"] == "judge"], ["openai"])
        self.assertEqual([(e["lens"], e["family"]) for e in p.events("review")],
                         [("correctness", "openai"), ("structure", "anthropic"), ("lean", "anthropic")])

    def test_a_pass_recorded_before_verdicts_named_their_agent_says_not_recorded(self):
        p = self.project()
        built_task(p, "7.1")
        judge_stop(p, judge_report("7.1", "pass"))
        older = [{key: value for key, value in entry.items() if key != "ran_on"} for entry in judge_history(p, "7.1")]
        p.write("backbone/.verdicts/7.1.judge.json", json.dumps({"task": "7.1", "kind": "judge", "history": older}))

        receipt = p.json("receipt", "7.1", "--json")
        receipt_text = p.harness("receipt", "7.1").stdout

        self.assertEqual((receipt["judged_by"], receipt["reviewed_by"]), (None, {}))
        self.assertIn("  - judge pass run on not recorded\n", receipt_text)

    def test_a_cli_without_a_declared_family_is_recorded_without_one(self):
        p = self.project(HARNESS_AGENT_FAMILIES=TWO_FAMILIES)
        built_task(p, "7.1")
        judge_stop(p, judge_report("7.1", "pass"), cli="opencode")

        receipt = p.json("receipt", "7.1", "--json")
        receipt_text = p.harness("receipt", "7.1").stdout

        self.assertEqual(receipt["judged_by"], {"agent": "opencode", "family": None})
        self.assertIn("judge pass run on opencode (family not declared)", receipt_text)

    def test_a_cli_declared_with_an_empty_family_is_recorded_without_one(self):
        p = self.project(HARNESS_AGENT_FAMILIES="claude=anthropic codex=openai opencode=")
        built_task(p, "7.1")
        judge_stop(p, judge_report("7.1", "pass"), cli="opencode")

        receipt = p.json("receipt", "7.1", "--json")

        self.assertEqual(receipt["judged_by"], {"agent": "opencode", "family": None})


class Contract(UsageFallback):
    USAGE_FIELDS = {"usage_limit", "retry_on", "needed"}

    def test_the_contract_declares_the_usage_limit_fields_and_event_kinds(self):
        p = self.project()

        contract = p.json("contract", "--json")
        step_fields = contract["commands"]["next"]["step_fields"]

        self.assertLessEqual(self.USAGE_FIELDS, set(step_fields["judge"]))
        self.assertLessEqual(self.USAGE_FIELDS | {"lenses"}, set(step_fields["review"]))
        self.assertLessEqual({"judged_by", "reviewed_by"}, set(contract["commands"]["receipt"]["fields"]))
        self.assertEqual(set(contract["events"]["kinds"]["usage-limit"]),
                         {"task", "role", "agent", "family", "error"})
        self.assertEqual(set(contract["events"]["kinds"]["round-fallback"]),
                         {"task", "role", "from", "to", "family"})

    def test_a_judge_step_without_a_usage_limit_carries_every_declared_field(self):
        p = self.judge_project()
        declared = p.json("contract", "--json")["commands"]["next"]["step_fields"]["judge"]

        step = p.json("next", "7.1", "--json")

        self.assertEqual(step["step"], "judge")
        self.assertLessEqual(self.USAGE_FIELDS, set(declared))
        self.assertLessEqual(set(declared), set(step))
        self.assertEqual((step["usage_limit"], step["retry_on"], step["needed"]), (None, [], None))

    def test_a_review_step_without_a_usage_limit_carries_every_declared_field(self):
        p = self.project(HARNESS_REVIEW="on")
        p.judged_task("7.1")
        declared = p.json("contract", "--json")["commands"]["next"]["step_fields"]["review"]

        step = p.json("next", "7.1", "--json")

        self.assertEqual(step["step"], "review")
        self.assertLessEqual(self.USAGE_FIELDS, set(declared))
        self.assertLessEqual(set(declared), set(step))
        self.assertEqual((step["usage_limit"], step["retry_on"], step["needed"]), (None, [], None))


class Setting(UsageFallback):
    def test_an_agent_may_not_change_the_families(self):
        p = self.project()

        edit = p.file_tool("Edit", "backbone/harness.conf", agent=None, old_string=FAMILIES_LINE,
                           new_string='HARNESS_AGENT_FAMILIES="claude=anthropic codex=openai opencode=google"')

        self.assertIn(FAMILIES_LINE, p.read("backbone/harness.conf"))
        self.assertEqual(edit.returncode, 2, edit.stderr)
        self.assertIn("HARNESS_AGENT_FAMILIES may only be changed by the user", edit.stderr)

    def test_an_agent_may_not_add_the_families_to_a_configuration_without_them(self):
        p = self.project()
        p.write("backbone/harness.conf", p.read("backbone/harness.conf").replace(FAMILIES_LINE + "\n", ""))

        edit = p.file_tool("Edit", "backbone/harness.conf", agent=None, old_string="HARNESS_AUTONOMY=",
                           new_string='HARNESS_AGENT_FAMILIES="claude=openai"\nHARNESS_AUTONOMY=')

        self.assertEqual(edit.returncode, 2, edit.stderr)
        self.assertIn("HARNESS_AGENT_FAMILIES may only be changed by the user", edit.stderr)

    def test_orca_dry_run_still_reads_the_agents_per_role(self):
        p = self.judge_project()

        result = p.harness("orca", "--dry-run", "--tasks", "7.1", "--agents", JUDGE_ON_CODEX, check=False,
                           env=AUTONOMOUS)

        self.assertIn("would drive task 7.1 (next: judge by the judge), agents "
                      "{'default': 'claude', 'judge': 'codex'}", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
