"""The external sandbox backend (HARNESS_SANDBOX_BACKEND=external, ADR-003): harness.py run brings each session's sandbox
up through a sandbox wrapper outside the project (HARNESS_SANDBOX_CMD), which the harness runs without a shell:

  ps <repo>                        the sandboxes up; one for this workspace stops the run
  up <repo> <task-workspace>       brings one up and prints its report, one JSON object
  exec <repo> <handle> -- <cmd>    the in-sandbox doctor, the agent command, then the session
  logs <repo> <handle>             saved next to the session's log
  down <repo> <handle>             after the session, and after a report the harness refuses

The report is the evidence: the harness trusts it without checking, and passes it into the sandbox as
HARNESS_SANDBOX_EVIDENCE, where the judge pass records it and the gates read it. No credential or setting value goes on
the wrapper's argv. The wrapper here is a fake that emulates the container: it runs the command after `--` in the
workspace with only the variables HARNESS_SANDBOX_ENV names, PATH, HOME and the container's HARNESS_AGENT_CMD. The
property check needs hypothesis and is skipped without it.
"""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

from hypothesis_profiles import examples

try:
    from hypothesis import given, settings, strategies as st
except ImportError:
    given = None


HARNESS = Path(__file__).resolve().parents[1]
ISOLATION = ("none", "custom", "container", "userspace-kernel", "microVM", "dedicated-VM")
CREDENTIALS = {"CLAUDE_CODE_OAUTH_TOKEN": "oauth-token-q7Zt41", "ANTHROPIC_API_KEY": "api-key-W3kx90",
               "OPENAI_API_KEY": "openai-key-R8mv52"}
# A harmless setting with a value no argv word holds by chance.
SETTING = ("HARNESS_SKILL_MAX_AGE", "987654")
REPORT = {"isolation_class": "container", "base_image_digest": "sha256:" + "a" * 64,
          "allowlist_hash": "sha256:" + "b" * 64, "backend": "fakebox", "backend_version": "1.2.3",
          "handle": "box-41", "extra": "not recorded"}
SPEC = """# Spec 7.1: Customer search

Task: 7.1
PRD: none
Change-Class: {change_class}

## Context
Support needs to find customers by name.

## Requirements
- REQ-7.1-1: The system shall return customers whose name contains the query, ignoring case.

## Acceptance criteria
- AC-7.1-1 (REQ-7.1-1): Given customers "Ana" and "Bob", when searching "an", then only "Ana" is returned.

## Non-functional requirements
- none

## Architecture
ADRs: ADR-001
Tech requirements:
- The search lives in src/search.py.

## Skills
- code-quality: all code

## Out of scope
- Fuzzy matching.

## Assumptions
- none

## Open questions
- none

## Approval
Approved-by: Ana (2026-11-01)
"""
JUDGE_PASS = {"verdict": "pass", "task": "7.1", "summary": "s", "findings": [],
              "criteria": [{"id": "AC-7.1-1", "met": True, "evidence": "src/search.py:2", "tests": ["test_contains"]}],
              "tests": {"command": "true", "result": "passed"}}
JUDGE_STOP = {"hook_event_name": "SubagentStop", "agent_type": "judge", "stop_hook_active": False,
              "last_assistant_message": "Done.\n\n```json\n%s\n```" % json.dumps(JUDGE_PASS)}

WRAPPER = """#!%s
import json, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "config.json")) as f:
    config = json.load(f)
args = sys.argv[1:]
with open(os.path.join(here, "calls.jsonl"), "a") as calls:
    calls.write(json.dumps({"argv": args, "env": dict(os.environ)}) + "\\n")
verb = args[0]
if verb == "ps":
    sys.stdout.write(config["ps_stdout"])
    sys.exit(config["ps_code"])
if verb == "up":
    with open(os.path.join(here, "workspace"), "w") as f:
        f.write(args[2])
    sys.stdout.write(config["up_stdout"])
    sys.exit(config["up_code"])
if verb == "logs":
    print("fake sandbox logs for " + args[2])
    sys.exit(0)
if verb == "down":
    sys.exit(0)
command = args[args.index("--") + 1:]
if command[0] == "timeout":
    command = command[4:]
env = {name: os.environ[name] for name in os.environ.get("HARNESS_SANDBOX_ENV", "").split()}
env.update(PATH=os.environ["PATH"], HOME=os.environ["HOME"], HARNESS_AGENT_CMD=config["agent_cmd"])
with open(os.path.join(here, "workspace")) as f:
    workspace = f.read()
sys.exit(subprocess.run(command, cwd=workspace, env=env).returncode)
"""

AGENT = """import json, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "agent.json"), "w") as f:
    json.dump({"env": dict(os.environ), "stdin": sys.stdin.read()}, f)
subprocess.run([sys.executable, "-B", "scripts/harness/lib/harness.py", "hook", "judge-stop"], input=%r, text=True)
"""


def environment(home, project):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_") and k != "CLAUDE_PROJECT_DIR"}
    for key in CREDENTIALS:
        env.pop(key, None)
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.com",
               GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.com", PYTHONDONTWRITEBYTECODE="1",
               HARNESS_VERIFY="off", HARNESS_REVIEW="off", HARNESS_DELIVER="off", HARNESS_TEST_CMD="true",
               CLAUDE_PROJECT_DIR=str(project), HOME=str(home))
    return env


class Project:
    """A full install whose task 7.1 (of change_class) is approved, judged by the griller and in state (" " or
    "WIP"), in a temporary folder of its own, with a HOME that trusts it."""

    def __init__(self, test, change_class="feature", state="WIP"):
        temp = tempfile.TemporaryDirectory(prefix="sandbox-external-")
        if isinstance(test, type):
            test.addClassCleanup(temp.cleanup)
        else:
            test.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.root = self.work / "project"
        self.root.mkdir()
        home = self.work / "home"
        home.mkdir()
        (home / ".claude.json").write_text(json.dumps({"projects": {str(self.root): {"hasTrustDialogAccepted": True}}}))
        self.env = environment(home, self.root)
        self.command("git", "init", "-q", "-b", "main")
        self.command(str(HARNESS / "bootstrap.sh"), str(self.root), "--name", "sandbox")
        self.commit("chore: adopt agentic harness")
        self.write("backbone/specs/7.1.md", SPEC.format(change_class=change_class))
        self.write("backbone/3-TASKS.md", self.read("backbone/3-TASKS.md") +
                   "- [ ] **Task 7.1: Customer search** (spec: backbone/specs/7.1.md)\n")
        self.write("src/search.py",
                   "def search(names, q):  # AC-7.1-1\n    return [n for n in names if q.lower() in n.lower()]\n")
        self.write("tests/test_search.py", "def test_contains():  # AC-7.1-1\n    assert True\n")
        self.hook("grill-stop", {"hook_event_name": "SubagentStop", "agent_type": "griller", "stop_hook_active": False,
                                 "last_assistant_message": "Done.\n\n```json\n%s\n```" % json.dumps(
                                     {"verdict": "pass", "task": "7.1", "questions": [], "summary": "s"})})
        self.write("backbone/3-TASKS.md", self.read("backbone/3-TASKS.md").replace(
            "- [ ] **Task 7.1", "- [%s] **Task 7.1" % state))
        self.commit("docs: task 7.1")

    def command(self, *args, input=None, **settings):
        return subprocess.run(args, cwd=self.root, env=dict(self.env, **settings), input=input, capture_output=True,
                              text=True)

    def commit(self, message):
        self.command("git", "add", "-A")
        self.command("git", "commit", "-qm", message)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.root / name).read_text(encoding="utf-8")

    def harness(self, *args, input=None, **settings):
        return self.command("python3", "-B", str(self.root / "scripts/harness/lib/harness.py"), *args, input=input,
                            **settings)

    def hook(self, event, data, **settings):
        return self.harness("hook", event, input=json.dumps(data), **settings)

    def autonomous(self, *args, **settings):
        return self.harness(*args, HARNESS_AUTONOMY="autonomous", HARNESS_VERIFY="block", **settings)

    def last_sandbox(self):
        """The sandbox recorded with task 7.1's latest judge pass."""
        return json.loads(self.read("backbone/.verdicts/7.1.judge.json"))["history"][-1]["sandbox"]


class Wrapper:
    """The fake sandbox wrapper, in a folder of its own outside the project, with its calls and the fake agent's
    record next to it."""

    def __init__(self, parent, up_stdout=json.dumps(REPORT), up_code=0, ps_stdout="", ps_code=0):
        self.folder = Path(tempfile.mkdtemp(prefix="wrapper-", dir=str(parent)))
        self.path = self.folder / "wrapper"
        self.path.write_text(WRAPPER % sys.executable)
        self.path.chmod(0o755)
        agent = self.folder / "agent.py"
        agent.write_text(AGENT % json.dumps(JUDGE_STOP))
        self.agent_command = "%s %s" % (shlex.quote(sys.executable), shlex.quote(str(agent)))
        (self.folder / "config.json").write_text(json.dumps(
            {"up_stdout": up_stdout, "up_code": up_code, "ps_stdout": ps_stdout, "ps_code": ps_code,
             "agent_cmd": self.agent_command}))

    def settings(self, **more):
        return dict(dict(HARNESS_SANDBOX_BACKEND="external", HARNESS_SANDBOX_START="on",
                         HARNESS_SANDBOX_CMD=str(self.path), HARNESS_RUN_ATTEMPTS="1"), **more)

    def calls(self):
        path = self.folder / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def verbs(self):
        return [call["argv"][0] for call in self.calls()]

    def agent(self):
        return json.loads((self.folder / "agent.json").read_text())


class Session(unittest.TestCase):
    """One run of task 7.1 through the fake wrapper, with credentials and a setting in the runner's environment."""

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls)
        cls.wrapper = Wrapper(cls.project.work)
        cls.run_result = cls.project.autonomous("run", "--only", "7.1",
                                                **cls.wrapper.settings(**dict(CREDENTIALS, **dict([SETTING]))))
        cls.calls = cls.wrapper.calls()
        cls.exec_calls = [call for call in cls.calls if call["argv"][0] == "exec"]

    def test_a_session_runs_ps_up_doctor_agent_command_session_logs_down_in_that_order(self):
        """Item 1: the full sequence, with the report's handle on every call after up."""
        self.assertEqual(self.wrapper.verbs(), ["ps", "up", "exec", "exec", "exec", "logs", "down"],
                         self.run_result.stdout + self.run_result.stderr)
        self.assertEqual(self.calls[1]["argv"], ["up", "sandbox", os.path.realpath(str(self.project.root))])
        self.assertEqual([call["argv"][:3] for call in self.calls[2:]], [[verb, "sandbox", "box-41"] for verb in (
            "exec", "exec", "exec", "logs", "down")])

    def test_the_doctor_and_the_agent_command_run_inside_before_the_session(self):
        """Item 1: exec 1 runs the harness's doctor, exec 2 reads the container's HARNESS_AGENT_CMD."""
        self.assertEqual(self.exec_calls[0]["argv"][3:5], ["--", "/bin/sh"])
        self.assertTrue(self.exec_calls[0]["argv"][-1].endswith(" doctor"), self.exec_calls[0]["argv"])
        self.assertEqual(self.exec_calls[1]["argv"][-1], 'printf %s "$HARNESS_AGENT_CMD"')

    def test_the_session_runs_the_sandboxs_agent_command_bounded_by_the_task_timeout(self):
        """Item 1: the session's exec ends with /bin/sh -c <the agent command the sandbox sets>."""
        self.assertEqual(self.exec_calls[2]["argv"][3:],
                         ["--", "timeout", "-k", "10", "3600", "/bin/sh", "-c", self.wrapper.agent_command])
        self.assertIn("Task 7.1", self.wrapper.agent()["stdin"])

    def test_run_says_the_isolation_class_the_wrapper_reported(self):
        """Item 1."""
        self.assertIn("isolation_class container", self.run_result.stdout)

    def test_the_sandboxs_logs_are_saved_next_to_the_sessions_log(self):
        """Item 1."""
        logs = list((self.project.root / ".git/harness/runs").rglob("*.sandbox.log"))

        self.assertEqual(len(logs), 1, self.run_result.stdout)
        self.assertIn("fake sandbox logs for box-41", logs[0].read_text())

    def test_no_credential_or_setting_value_goes_on_any_argv(self):
        """Item 2."""
        words = [word for call in self.calls for word in call["argv"]]
        for value in list(CREDENTIALS.values()) + [SETTING[1]]:
            with self.subTest(value=value):
                self.assertFalse([word for word in words if value in word], words)

    def test_the_session_gets_the_credentials_and_settings_in_its_environment(self):
        """Item 2: through HARNESS_SANDBOX_ENV, which names exactly what the wrapper forwards."""
        seen = self.wrapper.agent()["env"]
        forwarded = self.exec_calls[2]["env"]["HARNESS_SANDBOX_ENV"].split()

        for name, value in list(CREDENTIALS.items()) + [SETTING]:
            with self.subTest(name=name):
                self.assertEqual(seen.get(name), value)
                self.assertIn(name, forwarded)
        self.assertEqual(seen["HARNESS_SANDBOX_BACKEND"], "external")
        self.assertNotIn("HARNESS_SANDBOX_CMD", forwarded)

    def test_only_exec_gets_the_credentials(self):
        """Item 2: ps, up, logs and down run without them."""
        others = [call for call in self.calls if call["argv"][0] != "exec"]

        self.assertEqual(len(others), 4)
        for call in others:
            with self.subTest(verb=call["argv"][0]):
                self.assertFalse(set(CREDENTIALS) & set(call["env"]))

    def test_the_judge_pass_records_the_wrappers_report(self):
        """Item 4: the evidence recorded in the session's judge pass."""
        recorded = self.project.last_sandbox()

        self.assertEqual({key: recorded[key] for key in ("backend", "isolation_class", "base_image_digest",
                                                          "allowlist_hash", "control_plane", "credential_mode")},
                         {"backend": "external", "isolation_class": "container",
                          "base_image_digest": REPORT["base_image_digest"], "allowlist_hash": REPORT["allowlist_hash"],
                          "control_plane": "external", "credential_mode": "env"})
        self.assertEqual(recorded["wrapper"], {"backend": "fakebox", "backend_version": "1.2.3", "handle": "box-41"})
        self.assertNotIn("not recorded", json.dumps(recorded))

    def test_the_receipt_says_the_wrapper_reported_the_evidence(self):
        """Item 4."""
        text = self.project.harness("receipt", "7.1").stdout

        self.assertIn("the sandbox wrapper (HARNESS_SANDBOX_CMD) reported this evidence, and the harness trusts it "
                      "without checking: backend fakebox 1.2.3, handle box-41", text)
        self.assertIn("egress denials: not logged in that sandbox", text)


class OpenAIKeyOnly(unittest.TestCase):
    """One run of task 7.1 through the fake wrapper, with OPENAI_API_KEY and no Claude credential in the runner's
    environment, as a Codex session has."""
    KEY = ("OPENAI_API_KEY", CREDENTIALS["OPENAI_API_KEY"])

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls)
        cls.wrapper = Wrapper(cls.project.work)
        cls.run_result = cls.project.autonomous("run", "--only", "7.1", **cls.wrapper.settings(**dict([cls.KEY])))
        cls.calls = cls.wrapper.calls()

    def test_every_exec_names_the_key_and_the_session_gets_it_in_its_environment(self):
        exec_calls = [call for call in self.calls if call["argv"][0] == "exec"]

        self.assertEqual(len(exec_calls), 3, self.run_result.stdout + self.run_result.stderr)
        for call in exec_calls:
            with self.subTest(argv=call["argv"][3:5]):
                self.assertIn(self.KEY[0], call["env"]["HARNESS_SANDBOX_ENV"].split())
        self.assertEqual(self.wrapper.agent()["env"].get(self.KEY[0]), self.KEY[1])

    def test_ps_up_logs_and_down_run_without_the_key(self):
        others = {call["argv"][0]: call["env"] for call in self.calls if call["argv"][0] != "exec"}

        self.assertEqual(sorted(others), ["down", "logs", "ps", "up"])
        for verb, env in others.items():
            with self.subTest(verb=verb):
                self.assertNotIn(self.KEY[0], env)

    def test_the_key_goes_on_no_argv(self):
        words = [word for call in self.calls for word in call["argv"]]

        self.assertFalse([word for word in words if self.KEY[1] in word], words)

    def test_no_file_in_the_project_holds_the_key_logs_events_and_verdicts_included(self):
        files = [path for path in self.project.root.rglob("*") if path.is_file()]

        self.assertTrue([path for path in files if path.name.endswith(".sandbox.log")], files)
        self.assertIn(self.project.root / "backbone/.verdicts/7.1.judge.json", files)
        for path in files:
            with self.subTest(path=str(path.relative_to(self.project.root))):
                self.assertNotIn(self.KEY[1].encode(), path.read_bytes())

    def test_the_receipt_does_not_hold_the_key(self):
        receipt = self.project.harness("receipt", "7.1")

        self.assertIn("handle box-41", receipt.stdout, receipt.stdout + receipt.stderr)
        self.assertNotIn(self.KEY[1], receipt.stdout + receipt.stderr)

    def test_the_judge_pass_records_credential_mode_env(self):
        self.assertEqual(self.project.last_sandbox()["credential_mode"], "env")


class UnknownClass(unittest.TestCase):
    def test_an_isolation_class_the_harness_does_not_know_is_recorded_as_custom(self):
        """Item 4: an unknown isolation_class counts as custom, with a reason naming it."""
        project = Project(self)
        wrapper = Wrapper(project.work, up_stdout=json.dumps(dict(REPORT, isolation_class="gvisor-ish")))

        run = project.autonomous("run", "--only", "7.1", **wrapper.settings())

        self.assertIn("isolation_class custom", run.stdout, run.stdout + run.stderr)
        self.assertEqual(project.last_sandbox()["isolation_class"], "custom")
        self.assertIn("gvisor-ish", project.last_sandbox()["isolation_reason"])


class BrokenUp(unittest.TestCase):
    """Item 3: a report the harness can't use starts no session; the wrapper brings down what it can name."""
    CASES = {   # up's stdout, its exit code -> whether down is called
        "empty stdout": ("", 0, False),
        "not JSON": ("sandbox up\n", 0, False),
        "a JSON array": (json.dumps([REPORT]), 0, False),
        "a progress line before the object": ("pulling image...\n" + json.dumps(REPORT), 0, False),
        "a missing field": (json.dumps({k: v for k, v in REPORT.items() if k != "backend_version"}), 0, True),
        "a malformed base_image_digest": (json.dumps(dict(REPORT, base_image_digest="sha256:abc")), 0, True),
        "a handle starting with -": (json.dumps(dict(REPORT, handle="-rf")), 0, False),
        "a valid object with exit 1": (json.dumps(REPORT), 1, True),
        "isolation_class none": (json.dumps(dict(REPORT, isolation_class="none")), 0, True),
    }

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls)

    def test_a_broken_up_starts_no_session(self):
        for name, (stdout, code, down) in self.CASES.items():
            with self.subTest(case=name):
                wrapper = Wrapper(self.project.work, up_stdout=stdout, up_code=code)

                run = self.project.autonomous("run", "--only", "7.1", **wrapper.settings())

                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
                self.assertIn("the sandbox could not start", run.stdout)
                self.assertNotIn("exec", wrapper.verbs())
                self.assertEqual(wrapper.verbs(), ["ps", "up", "down"] if down else ["ps", "up"])

    def test_a_sandbox_that_does_not_isolate_is_refused_with_that_reason(self):
        wrapper = Wrapper(self.project.work, up_stdout=json.dumps(dict(REPORT, isolation_class="none")))

        run = self.project.autonomous("run", "--only", "7.1", **wrapper.settings())

        self.assertIn("doesn't isolate the sessions", run.stdout)


class Ps(unittest.TestCase):
    """Item 7: ps decides whether up runs at all. up fails here, so no session runs."""

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls)

    def run_with(self, **wrapper):
        wrapper = Wrapper(self.project.work, up_stdout="", **wrapper)
        return self.project.autonomous("run", "--only", "7.1", **wrapper.settings()), wrapper

    def test_a_sandbox_up_for_this_workspace_stops_the_run_before_up(self):
        run, wrapper = self.run_with(ps_stdout="box-7\t%s\n" % self.project.root)

        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertEqual(wrapper.verbs(), ["ps"])
        self.assertIn("already up (handle box-7)", run.stdout)
        self.assertIn("%s down sandbox box-7" % wrapper.path, run.stdout)

    def test_a_sandbox_up_for_another_workspace_does_not(self):
        run, wrapper = self.run_with(ps_stdout="box-8\t/elsewhere/project\n")

        self.assertEqual(wrapper.verbs(), ["ps", "up"], run.stdout + run.stderr)

    def test_a_failing_ps_stops_the_run(self):
        for name, settings in (("non-zero exit", {"ps_code": 3}), ("a malformed line", {"ps_stdout": "box-9 /x\n"})):
            with self.subTest(case=name):
                run, wrapper = self.run_with(**settings)

                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
                self.assertIn("the sandbox wrapper's ps", run.stdout)
                self.assertEqual(wrapper.verbs(), ["ps"])


class Gate(unittest.TestCase):
    """Item 5: by default (auto) autonomous schema work needs container, and an unknown class reported by the wrapper
    is only custom."""

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls, change_class="schema")

    def judged_and_finished(self, reported):
        evidence = json.dumps(dict(REPORT, isolation_class=reported))
        self.project.hook("judge-stop", JUDGE_STOP, HARNESS_SANDBOX_BACKEND="external",
                          HARNESS_SANDBOX_EVIDENCE=evidence)
        line = "- [WIP] **Task 7.1: Customer search**"
        return self.project.hook("pre-tool-use", {"agent_id": "session", "tool_name": "Edit", "tool_input": {
            "file_path": str(self.project.root / "backbone/3-TASKS.md"), "old_string": line,
            "new_string": line.replace("[WIP]", "[x]")}}, HARNESS_AUTONOMY="autonomous")

    def test_a_judge_pass_in_a_sandbox_of_an_unknown_class_cannot_finish_schema_work(self):
        finish = self.judged_and_finished("gvisor-ish")

        self.assertEqual(finish.returncode, 2, finish.stdout + finish.stderr)
        self.assertIn("isolation_class custom", finish.stdout + finish.stderr)

    def test_a_judge_pass_in_a_container_the_wrapper_reported_passes_the_sandbox_gate(self):
        finish = self.judged_and_finished("container")

        self.assertEqual(finish.returncode, 0, finish.stdout + finish.stderr)


class StartGate(unittest.TestCase):
    def test_schema_work_does_not_start_in_a_sandbox_of_an_unknown_class(self):
        """Item 5: the start gate reads the session's HARNESS_SANDBOX_EVIDENCE."""
        project = Project(self, change_class="schema", state=" ")
        line = "- [ ] **Task 7.1: Customer search**"

        start = project.hook("pre-tool-use", {"agent_id": "session", "tool_name": "Edit", "tool_input": {
            "file_path": str(project.root / "backbone/3-TASKS.md"), "old_string": line,
            "new_string": line.replace("[ ]", "[WIP]")}}, HARNESS_AUTONOMY="autonomous",
            HARNESS_SANDBOX_BACKEND="external", HARNESS_SANDBOX_EVIDENCE=json.dumps(dict(REPORT,
                                                                                    isolation_class="gvisor-ish")))

        self.assertEqual(start.returncode, 2, start.stdout + start.stderr)
        self.assertIn("isolation_class custom", start.stdout + start.stderr)


class UserOnly(unittest.TestCase):
    """Item 6: only the user chooses the backend and the wrapper."""

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls)

    def doctor_and_run(self, command, **settings):
        values = dict(HARNESS_SANDBOX_BACKEND="external", HARNESS_SANDBOX_START="on", HARNESS_SANDBOX_CMD=command,
                      **settings)
        return self.project.harness("doctor", **values), self.project.autonomous("run", "--only", "7.1", **values)

    def test_agents_cannot_edit_the_backend_or_the_wrapper_into_harness_conf(self):
        """Item 6a."""
        for old, new in (('HARNESS_SANDBOX_CMD=""', 'HARNESS_SANDBOX_CMD="/tmp/w"'),
                         ('HARNESS_SANDBOX_BACKEND="devcontainer"', 'HARNESS_SANDBOX_BACKEND="external"')):
            with self.subTest(change=new):
                self.assertIn(old, self.project.read("backbone/harness.conf"))

                hook = self.project.hook("pre-tool-use", {"agent_id": "a1", "tool_name": "Edit", "tool_input": {
                    "file_path": str(self.project.root / "backbone/harness.conf"), "old_string": old,
                    "new_string": new}})

                self.assertEqual(hook.returncode, 2, hook.stdout + hook.stderr)
                self.assertIn("may only be changed by the user", hook.stdout + hook.stderr)

    def test_verify_refuses_a_staged_change_of_the_wrapper(self):
        """Item 6b."""
        kept = self.project.read("backbone/harness.conf")
        self.addCleanup(self.project.command, "git", "checkout", "HEAD", "--", "backbone/harness.conf")
        self.project.write("backbone/harness.conf", kept.replace('HARNESS_SANDBOX_CMD=""',
                                                                 'HARNESS_SANDBOX_CMD="/tmp/w"'))
        self.project.command("git", "add", "backbone/harness.conf")

        verify = self.project.harness("verify", HARNESS_VERIFY="block")

        self.assertEqual(verify.returncode, 1, verify.stdout + verify.stderr)
        self.assertIn("HARNESS_SANDBOX_CMD", verify.stdout)

    def test_agents_cannot_set_the_backend_the_wrapper_or_the_evidence_from_the_shell(self):
        """Item 6c."""
        for command in ("HARNESS_SANDBOX_CMD=/tmp/w python3 scripts/harness/lib/harness.py run",
                        "export HARNESS_SANDBOX_BACKEND=external",
                        "env HARNESS_SANDBOX_CMD=/tmp/w python3 scripts/harness/lib/harness.py run",
                        "export HARNESS_SANDBOX_EVIDENCE='{}'"):
            with self.subTest(command=command):
                hook = self.project.hook("pre-tool-use", {"agent_id": "a1", "tool_name": "Bash",
                                                          "tool_input": {"command": command}})

                self.assertEqual(hook.returncode, 2, hook.stdout + hook.stderr)

    def test_a_wrapper_the_harness_cannot_trust_or_run_is_a_doctor_error_and_starts_nothing(self):
        """Item 6d."""
        inside = Wrapper(self.project.root)
        self.addCleanup(subprocess.run, ["rm", "-rf", str(inside.folder)])
        outside = Wrapper(self.project.work)
        link = self.project.work / "link-to-inside"
        link.symlink_to(inside.path)
        plain = self.project.work / "not-executable"
        plain.write_text("#!/bin/sh\n")
        cases = {"inside the project": (str(inside.path), inside), "a symlink into the project": (str(link), inside),
                 "a relative path": ("wrapper", outside), "a missing file": (str(self.project.work / "missing"), None),
                 "a file that isn't executable": (str(plain), None), "an empty value": ("", None)}
        for name, (command, wrapper) in cases.items():
            with self.subTest(case=name):
                doctor, run = self.doctor_and_run(command)

                self.assertEqual(doctor.returncode, 1, doctor.stdout)
                self.assertIn("HARNESS_SANDBOX_CMD", doctor.stdout)
                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
                self.assertEqual(wrapper.calls() if wrapper else [], [])

    def test_the_external_backend_needs_start_on_outside_the_sandbox_only(self):
        """Item 6e."""
        wrapper = Wrapper(self.project.work)
        outside = self.project.harness("doctor", **wrapper.settings(HARNESS_SANDBOX_START="off"))
        inside = self.project.harness("doctor", **wrapper.settings(HARNESS_SANDBOX_START="off",
                                                                   HARNESS_SANDBOX_EVIDENCE=json.dumps(REPORT)))

        self.assertEqual(outside.returncode, 1, outside.stdout)
        self.assertIn("HARNESS_SANDBOX_START is off", outside.stdout)
        self.assertNotIn("HARNESS_SANDBOX_START", inside.stdout)

    def test_a_dry_run_names_the_wrapper(self):
        wrapper = Wrapper(self.project.work)

        run = self.project.autonomous("run", "--dry-run", **wrapper.settings())

        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("with the sandbox wrapper %s" % wrapper.path, run.stdout)
        self.assertEqual(wrapper.calls(), [])

    def test_a_runner_inside_the_wrappers_sandbox_brings_up_no_other_sandbox(self):
        wrapper = Wrapper(self.project.work)

        run = self.project.autonomous("run", "--dry-run",
                                      **wrapper.settings(HARNESS_SANDBOX_EVIDENCE=json.dumps(REPORT)))

        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("would resume task 7.1", run.stdout)
        self.assertNotIn("would bring up", run.stdout)
        self.assertEqual(wrapper.calls(), [])


class Evidence(unittest.TestCase):
    """Item 8: whatever HARNESS_SANDBOX_EVIDENCE holds, the judge pass records a known class, above custom only when
    the report names exactly that class."""

    @classmethod
    def setUpClass(cls):
        cls.project = Project(cls)

    if given is not None:
        @settings(max_examples=examples(20), deadline=None)
        @given(reported=st.sampled_from(ISOLATION + ("gvisor-ish", "Container", "microvm", "")),
               raw=st.one_of(st.none(), st.text(alphabet=st.characters(blacklist_categories=("Cs",),
                                                                       blacklist_characters="\x00"), max_size=80)))
        def test_any_evidence_records_a_known_class_above_custom_only_when_reported_exactly(self, reported, raw):
            evidence = raw if raw is not None else json.dumps(dict(REPORT, isolation_class=reported))
            exact = raw is None and reported in ISOLATION

            self.project.hook("judge-stop", JUDGE_STOP, HARNESS_SANDBOX_BACKEND="external",
                              HARNESS_SANDBOX_EVIDENCE=evidence)
            recorded = self.project.last_sandbox()["isolation_class"]

            self.assertIn(recorded, ISOLATION)
            self.assertTrue(ISOLATION.index(recorded) <= 1 or (exact and recorded == reported), (evidence, recorded))


if __name__ == "__main__":
    unittest.main()
