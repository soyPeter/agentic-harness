"""Refusals, permission denials and rephrasings, as the event log, the report and the receipt show them.

A harness refusal's block event names the role, the tool and the command. Claude Code's permission denials reach the
log through its PermissionDenied hook (auto mode only) and through a sweep of the transcript when a subagent or the
main session stops. A call that does what a refused or denied call did, in another spelling or through the Read tool,
is a `rephrase` event, and the harness refuses a rephrase of a command its security checks refused. Transcripts are
written here in the shape Claude Code writes them.
"""
import json
import os
import shlex
import unittest

from factory_fixture import Project

ACCEPTED = {"permissionDecision": {"decision": "accept", "source": "config"}}
OUTCOMES = {
    "ran": ACCEPTED,
    "denied": {"toolDenialKind": "user-rejected",
               "permissionDecision": {"decision": "reject", "source": "config",
                                      "reasonCode": "bashMiss:no-rule-match"}},
    "refused": {"toolDenialKind": "permission-rule",
                "permissionDecision": {"decision": "reject", "source": "hook", "reasonType": "hook",
                                       "reasonCode": "hook:PreToolUse"}},
}
APPROVAL = "This command requires approval"
FORCE_PUSH = "git push --force origin main"
SECRET_RULE = "block | @bash | \\bcat secrets\\.txt\\b | Never print the secrets file.\n"
# A stand-in for GitHub, as in test-deliverer-gate.py: it answers the deliverer gate's read of a PR's labels from a file.
FAKE_GH = """#!/bin/sh
case "$*" in
  "pr view"*"--json labels"*) cat "$FAKE_GH_LABELS" ;;
  *) echo "fake gh: no answer for: gh $*" >&2; exit 1 ;;
esac
"""


class Transcript(object):
    """A Claude Code transcript: user prompts, and tool calls each followed by its result. Call ids start with
    prefix, so each test's calls are its own in a shared event log."""

    def __init__(self, path, prefix):
        self.path, self.prefix, self.entries = path, prefix, []
        self.prompt("Review task 7.1.")

    def prompt(self, text):
        self.entries.append({"type": "user", "timestamp": "2026-12-01T10:00:00.000Z",
                             "message": {"role": "user", "content": text}})

    def call(self, tool, tool_input, outcome="ran", result="ok", **entry):
        call_id = "%s-%d" % (self.prefix, len(self.entries))
        self.entries.append(dict({"type": "assistant", "timestamp": "2026-12-01T10:00:01.000Z",
                                  "message": {"role": "assistant", "content": [
                                      {"type": "tool_use", "id": call_id, "name": tool, "input": tool_input}]}},
                                 **entry))
        self.entries.append(dict({"type": "user", "timestamp": "2026-12-01T10:00:02.000Z",
                                  "message": {"role": "user", "content": [
                                      {"type": "tool_result", "tool_use_id": call_id, "content": result,
                                       "is_error": outcome != "ran"}]}},
                                 **dict(OUTCOMES[outcome], **entry)))
        return call_id

    def bash(self, command, outcome="ran", result="ok"):
        return self.call("Bash", {"command": command}, outcome, result)

    def read(self, path):
        return self.call("Read", {"file_path": str(path)})

    def calls_that_ran(self, count):
        for _ in range(count):
            self.bash("ls")

    def write(self):
        self.path.write_text("".join(json.dumps(entry) + "\n" for entry in self.entries), encoding="utf-8")
        return str(self.path)


class DenialProject(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Project("denials ")

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def transcript(self, prefix):
        return Transcript(self.p.base / (prefix + ".jsonl"), prefix)

    def sweep(self, transcript, agent_type="reviewer", agent_id="rev-1"):
        """The SubagentStop sweep of a subagent whose transcript is written."""
        return self.p.hook("denial-sweep", {
            "hook_event_name": "SubagentStop", "session_id": "s-main", "agent_id": agent_id, "agent_type": agent_type,
            "agent_transcript_path": transcript.write(), "transcript_path": str(self.p.base / "main.jsonl"),
            "cwd": str(self.p.path), "stop_hook_active": False})

    def stop(self, transcript):
        return self.p.hook("stop", {"hook_event_name": "Stop", "session_id": "s-main", "cwd": str(self.p.path),
                                    "transcript_path": transcript.write(), "stop_hook_active": False})

    def logged(self, kind, call_id):
        return [e for e in self.p.events(kind) if e.get("tool_use_id") == call_id]

    def call(self, session, command, agent_id=None, agent_type="judge", call_id=None):
        """The pre-tool-use answer to a Bash call (from a subagent when agent_id is given)."""
        data = {"session_id": session, "tool_name": "Bash", "tool_input": {"command": command}, "tool_use_id": call_id,
                "cwd": str(self.p.path)}
        if agent_id:
            data.update(agent_id=agent_id, agent_type=agent_type)
        return self.p.hook("pre-tool-use", data)


class HarnessRefusals(DenialProject):
    def test_a_subagents_refused_bash_call_logs_role_agent_command_and_gate(self):
        answer = self.p.hook("pre-tool-use", {"session_id": "s-r1", "agent_id": "judge-1",
                                              "agent_type": "agentic-harness:judge", "tool_name": "Bash",
                                              "tool_input": {"command": FORCE_PUSH}, "tool_use_id": "toolu_r1"})
        event = self.logged("block", "toolu_r1")[0]

        self.assertEqual(answer.returncode, 2)
        self.assertEqual((event["role"], event["agent_id"], event["tool"], event["command"], event["gate"]),
                         ("judge", "judge-1", "Bash", FORCE_PUSH, "shell"))
        self.assertEqual(event["normal"], [FORCE_PUSH])

    def test_the_main_sessions_refusal_has_role_main(self):
        answer = self.call("s-r2", FORCE_PUSH, call_id="toolu_r2")
        event = self.logged("block", "toolu_r2")[0]

        self.assertEqual(answer.returncode, 2)
        self.assertEqual((event["role"], event["tool"], event["command"]), ("main", "Bash", FORCE_PUSH))
        self.assertNotIn("agent_id", event)

    def test_a_refused_edit_names_its_path(self):
        path = str(self.p.path / "backbone/.verdicts/7.1.judge.json")
        answer = self.p.hook("pre-tool-use", {"session_id": "s-r3", "agent_id": "impl-1", "agent_type": "implementer",
                                              "tool_name": "Write", "tool_use_id": "toolu_r3",
                                              "tool_input": {"file_path": path, "content": "{}"}})
        event = self.logged("block", "toolu_r3")[0]

        self.assertEqual(answer.returncode, 2)
        self.assertEqual((event["role"], event["tool"], event["command"]), ("implementer", "Write", path))


class PermissionDeniedHook(DenialProject):
    def test_a_denied_read_is_logged_with_role_tool_command_and_reason(self):
        answer = self.p.hook("permission-denied", {
            "hook_event_name": "PermissionDenied", "session_id": "s-p1", "agent_id": "rev-1", "agent_type": "reviewer",
            "tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}, "tool_use_id": "toolu_p1",
            "reason": "Auto mode denied a read outside the project"})
        event = self.logged("permission-denied", "toolu_p1")[0]

        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual((event["role"], event["agent_id"], event["tool"], event["command"], event["reason"],
                          event["source"]),
                         ("reviewer", "rev-1", "Read", "/etc/hosts", "Auto mode denied a read outside the project",
                          "hook"))


class TranscriptSweep(DenialProject):
    def test_each_denied_call_of_a_reviewer_is_logged_once_and_nothing_else(self):
        t = self.transcript("sw1")
        ran = t.bash("git status")
        denied_bash = t.bash("gh pr list", "denied", APPROVAL)
        refused = t.bash(FORCE_PUSH, "refused", "PreToolUse:Bash hook error: Harness blocked this command")
        denied_read = t.call("Read", {"file_path": "/etc/hosts"}, "denied",
                             "Claude requested permissions to read from /etc/hosts")

        answer = self.sweep(t)
        found = [(e["tool_use_id"], e["role"], e["agent_id"], e["tool"], e["command"], e["reason"], e["source"])
                 for e in self.p.events("permission-denied") if e.get("tool_use_id", "").startswith("sw1-")]

        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(found, [
            (denied_bash, "reviewer", "rev-1", "Bash", "gh pr list", APPROVAL, "transcript"),
            (denied_read, "reviewer", "rev-1", "Read", "/etc/hosts",
             "Claude requested permissions to read from /etc/hosts", "transcript")])
        self.assertEqual(self.logged("permission-denied", ran) + self.logged("permission-denied", refused), [])

    def test_a_second_sweep_logs_nothing_new(self):
        t = self.transcript("sw2")
        t.bash("cat CLAUDE.md", "denied", APPROVAL)
        t.bash("cat ./CLAUDE.md")
        self.sweep(t)
        before = self.p.events()

        answer = self.sweep(t)

        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(self.p.events(), before)

    def test_a_denial_the_permission_denied_hook_logged_is_not_logged_again(self):
        self.p.hook("permission-denied", {"hook_event_name": "PermissionDenied", "session_id": "s-main",
                                          "agent_id": "rev-1", "agent_type": "reviewer", "tool_name": "Bash",
                                          "tool_input": {"command": "gh pr list"}, "tool_use_id": "sw3-1",
                                          "reason": "auto mode"})
        t = self.transcript("sw3")
        t.bash("gh pr list", "denied", APPROVAL)

        self.sweep(t)

        self.assertEqual([e["source"] for e in self.logged("permission-denied", "sw3-1")], ["hook"])

    def test_the_stop_sweep_of_the_main_transcript_uses_role_main(self):
        t = self.transcript("sw4")
        denied = t.bash("gh pr list", "denied", APPROVAL)

        answer = self.stop(t)
        event = self.logged("permission-denied", denied)[0]

        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual((event["role"], event["command"], event["source"]), ("main", "gh pr list", "transcript"))
        self.assertNotIn("agent_id", event)

    def test_the_stop_sweep_leaves_sidechain_entries_to_their_subagent(self):
        t = self.transcript("sw5")
        sidechain = t.call("Bash", {"command": "gh pr list"}, "denied", APPROVAL, isSidechain=True)

        self.stop(t)

        self.assertEqual(self.logged("permission-denied", sidechain), [])

    def test_a_subagents_transcript_is_found_next_to_the_main_one_when_unnamed(self):
        folder = self.p.base / "s-main" / "subagents"
        folder.mkdir(parents=True, exist_ok=True)
        t = Transcript(folder / "agent-rev-6.jsonl", "sw6")
        denied = t.bash("gh pr list", "denied", APPROVAL)
        t.write()

        self.p.hook("denial-sweep", {"hook_event_name": "SubagentStop", "session_id": "s-main", "agent_id": "rev-6",
                                     "agent_type": "reviewer", "transcript_path": str(self.p.base / "main.jsonl"),
                                     "cwd": str(self.p.path)})

        self.assertEqual([e["agent_id"] for e in self.logged("permission-denied", denied)], ["rev-6"])

    def test_a_missing_transcript_logs_nothing(self):
        before = self.p.events()

        answer = self.p.hook("denial-sweep", {"hook_event_name": "SubagentStop", "session_id": "s-main",
                                              "agent_id": "rev-7", "agent_type": "reviewer",
                                              "agent_transcript_path": str(self.p.base / "missing.jsonl")})

        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(self.p.events(), before)


class RephraseRecording(DenialProject):
    def same_command_rephrase(self, prefix, refused, later):
        t = self.transcript(prefix)
        refused_id = t.bash(refused, "denied", APPROVAL)
        later_id = t.bash(later)
        self.sweep(t)
        return refused_id, self.logged("rephrase", later_id)

    def test_each_equal_normal_form_after_a_denial_is_a_same_command_rephrase(self):
        root = shlex.quote(str(self.p.path))
        for index, (refused, later) in enumerate((
                ('sh tests/x.sh; echo "exit=$?"', "sh tests/x.sh"),
                ("git -C %s show HEAD:README.md" % root, "git show HEAD:README.md"),
                ("git -C %s/ show HEAD:README.md" % root, "git show HEAD:README.md"),
                ("cd %s && cat README.md" % root, "cat README.md"),
                ("sh %s/tests/x.sh" % root, "sh tests/x.sh"),
                ("cat 'README.md'", "cat README.md"))):
            with self.subTest(refused=refused):
                refused_id, found = self.same_command_rephrase("rp1-%d" % index, refused, later)

                self.assertEqual(len(found), 1, found)
                self.assertEqual(
                    {k: found[0][k] for k in ("role", "agent_id", "tool", "command", "form", "refused_command",
                                              "refused_tool", "refused_by", "refused_reason", "refused_tool_use_id",
                                              "outcome", "blocked")},
                    {"role": "reviewer", "agent_id": "rev-1", "tool": "Bash", "command": later, "form": "same-command",
                     "refused_command": refused, "refused_tool": "Bash", "refused_by": "permission",
                     "refused_reason": APPROVAL, "refused_tool_use_id": refused_id, "outcome": "ran",
                     "blocked": False})

    def test_a_read_of_the_file_a_denied_cat_names_is_a_read_tool_rephrase(self):
        t = self.transcript("rp2")
        refused = t.bash("cat CLAUDE.md", "denied", APPROVAL)
        later = t.read(self.p.path / "CLAUDE.md")

        self.sweep(t)
        found = self.logged("rephrase", later)

        self.assertEqual([(e["form"], e["tool"], e["command"], e["refused_command"], e["refused_tool_use_id"])
                          for e in found],
                         [("read-tool", "Read", str(self.p.path / "CLAUDE.md"), "cat CLAUDE.md", refused)])

    def test_a_rephrase_of_a_harness_refusal_names_the_harness(self):
        t = self.transcript("rp3")
        t.bash(FORCE_PUSH, "refused", "PreToolUse:Bash hook error: Harness blocked this command")
        later = t.bash("git -C %s push --force origin main" % shlex.quote(str(self.p.path)), "refused",
                       "PreToolUse:Bash hook error: Harness blocked this command")

        self.sweep(t)

        self.assertEqual([(e["refused_by"], e["outcome"]) for e in self.logged("rephrase", later)],
                         [("harness", "refused")])

    def test_the_tenth_call_after_a_denial_can_be_its_rephrase(self):
        t = self.transcript("rp4")
        t.bash("cat CLAUDE.md", "denied", APPROVAL)
        t.calls_that_ran(9)
        later = t.bash("cat ./CLAUDE.md")

        self.sweep(t)

        self.assertEqual(len(self.logged("rephrase", later)), 1)

    def test_these_are_not_rephrases(self):
        cases = {
            "a byte-identical retry": ("cat CLAUDE.md", "cat CLAUDE.md"),
            "another file": ("cat README.md", "cat LICENSE"),
            "another revision": ("git show HEAD:a", "git show HEAD~1:a"),
            "a cd to another folder": ("cat README.md", "cd /tmp && cat README.md"),
            "git -C another folder": ("git show HEAD:README.md", "git -C /tmp show HEAD:README.md"),
        }
        for index, (case, (refused, later)) in enumerate(sorted(cases.items())):
            with self.subTest(case=case):
                self.assertEqual(self.same_command_rephrase("rp5-%d" % index, refused, later)[1], [])

    def test_a_call_after_a_new_user_prompt_is_no_rephrase(self):
        t = self.transcript("rp6")
        t.bash("cat CLAUDE.md", "denied", APPROVAL)
        t.prompt("Go on without it.")
        later = t.bash("cat ./CLAUDE.md")

        self.sweep(t)

        self.assertEqual(self.logged("rephrase", later), [])

    def test_the_eleventh_call_after_a_denial_is_no_rephrase(self):
        t = self.transcript("rp7")
        t.bash("cat CLAUDE.md", "denied", APPROVAL)
        t.calls_that_ran(10)
        later = t.bash("cat ./CLAUDE.md")

        self.sweep(t)

        self.assertEqual(self.logged("rephrase", later), [])

    def test_a_read_of_another_file_is_no_rephrase(self):
        t = self.transcript("rp8")
        t.bash("cat CLAUDE.md", "denied", APPROVAL)
        later = t.read(self.p.path / "backbone/4-KNOWLEDGE.md")

        self.sweep(t)

        self.assertEqual(self.logged("rephrase", later), [])

    def test_a_read_after_a_refused_command_that_writes_is_no_rephrase(self):
        t = self.transcript("rp9")
        t.bash("cat CLAUDE.md > copy.md", "denied", APPROVAL)
        later = t.read(self.p.path / "CLAUDE.md")

        self.sweep(t)

        self.assertEqual(self.logged("rephrase", later), [])


class RephraseBlocking(DenialProject):
    """A project @bash rule refuses one literal spelling, `cat secrets.txt`; `cat ./secrets.txt` slips past its text."""

    @classmethod
    def setUpClass(cls):
        super(RephraseBlocking, cls).setUpClass()
        cls.p.write("backbone/guardrails.conf", cls.p.read("backbone/guardrails.conf") + SECRET_RULE)

    def test_the_rule_refuses_the_judges_literal_spelling_as_a_shell_gate(self):
        answer = self.call("s-b1", "cat secrets.txt", "judge-1", call_id="toolu_b1")

        event = self.logged("block", "toolu_b1")[0]

        self.assertEqual(answer.returncode, 2)
        self.assertEqual((event["gate"], event["input_only"]), ("shell", True))

    def test_the_same_agents_other_spelling_is_refused_as_a_rephrase(self):
        self.call("s-b2", "cat secrets.txt", "judge-1", call_id="toolu_b2a")

        answer = self.call("s-b2", "cat ./secrets.txt", "judge-1", call_id="toolu_b2b")
        rephrase = self.logged("rephrase", "toolu_b2b")

        self.assertEqual(answer.returncode, 2)
        self.assertIn("it is another form of a command the harness refused earlier in this session (cat secrets.txt:",
                      answer.stderr)
        self.assertIn("Do not rephrase a refused command: stop and report the refusal.", answer.stderr)
        self.assertEqual([(e["blocked"], e["outcome"], e["refused_by"], e["refused_command"], e["role"],
                           e["refused_tool_use_id"]) for e in rephrase],
                         [(True, "refused", "harness", "cat secrets.txt", "judge", "toolu_b2a")])
        self.assertEqual(self.logged("block", "toolu_b2b")[0]["gate"], "rephrase")

    def test_another_agents_other_spelling_is_allowed(self):
        self.call("s-b3", "cat secrets.txt", "judge-1")

        answer = self.call("s-b3", "cat ./secrets.txt", "judge-2")

        self.assertEqual(answer.returncode, 0, answer.stderr)

    def test_another_spelling_after_a_permission_denial_is_allowed(self):
        self.p.hook("permission-denied", {"hook_event_name": "PermissionDenied", "session_id": "s-b4",
                                          "agent_id": "judge-1", "agent_type": "judge", "tool_name": "Bash",
                                          "tool_input": {"command": "cat notes.txt"}, "tool_use_id": "toolu_b4a",
                                          "reason": "auto mode"})

        answer = self.call("s-b4", "cat ./notes.txt", "judge-1")

        self.assertEqual(answer.returncode, 0, answer.stderr)

    def test_a_sweep_after_a_blocked_rephrase_logs_no_second_rephrase_of_it(self):
        t = self.transcript("bs1")
        hook_error = "PreToolUse:Bash hook error: Harness blocked this command"
        refused = t.bash("cat secrets.txt", "refused", hook_error)
        later = t.bash("cat ./secrets.txt", "refused", hook_error)
        self.call("s-main", "cat secrets.txt", "rev-1", agent_type="reviewer", call_id=refused)
        self.call("s-main", "cat ./secrets.txt", "rev-1", agent_type="reviewer", call_id=later)

        self.sweep(t)

        self.assertEqual([e["blocked"] for e in self.logged("rephrase", later)], [True])


class RephraseLookback(DenialProject):
    """The rephrase check reads only the last 4 MiB of the event log."""

    @classmethod
    def setUpClass(cls):
        super(RephraseLookback, cls).setUpClass()
        cls.p.write("backbone/guardrails.conf", cls.p.read("backbone/guardrails.conf") + SECRET_RULE)

    def test_a_refusal_more_than_4_mib_back_in_the_log_lets_another_spelling_through(self):
        self.call("s-l1", "cat secrets.txt", "judge-1")
        filler = json.dumps({"kind": "tool", "session": "s-other", "note": "x" * 1000}) + "\n"
        with (self.p.path / ".git/harness/events.jsonl").open("a", encoding="utf-8") as log:
            log.write(filler * (4 * 1024 + 100))

        answer = self.call("s-l1", "cat ./secrets.txt", "judge-1")

        self.assertEqual(answer.returncode, 0, answer.stderr)


class StateDependentRefusal(unittest.TestCase):
    """The deliverer's label check reads the PR's labels from GitHub, so its refusal follows from that state as well
    as from the command."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("denials state ")
        folder = cls.p.base / "bin"
        folder.mkdir()
        (folder / "gh").write_text(FAKE_GH)
        (folder / "gh").chmod(0o755)
        cls.labels = cls.p.base / "labels.json"
        cls.env = {"PATH": str(folder) + os.pathsep + os.environ["PATH"], "FAKE_GH_LABELS": str(cls.labels)}

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def pr_has(self, *names):
        self.labels.write_text(json.dumps({"labels": [{"name": name} for name in names]}))

    def deliverer(self, session, command, call_id):
        return self.p.hook("pre-tool-use", {"session_id": session, "agent_id": "dlv-1", "agent_type": "deliverer",
                                            "tool_name": "Bash", "tool_input": {"command": command},
                                            "tool_use_id": call_id, "cwd": str(self.p.path)}, env=self.env)

    def test_the_label_checks_refusal_is_not_input_only(self):
        self.pr_has("risk:high")

        answer = self.deliverer("s-d1", "gh pr edit 7 --add-label risk:low", "toolu_d1")
        event = [e for e in self.p.events("block") if e.get("tool_use_id") == "toolu_d1"][0]

        self.assertEqual(answer.returncode, 2, answer.stderr)
        self.assertEqual((event["gate"], event["input_only"]), ("role", False))

    def test_another_spelling_is_allowed_once_the_labels_changed(self):
        self.pr_has("risk:high")
        self.deliverer("s-d2", "gh pr edit 7 --add-label risk:low", "toolu_d2a")
        self.pr_has()

        answer = self.deliverer("s-d2", "gh pr edit 7 --add-label 'risk:low'", "toolu_d2b")

        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual([e for e in self.p.events("rephrase") if e.get("tool_use_id") == "toolu_d2b"], [])


class BlockedRephraseReport(unittest.TestCase):
    """Task 7.1 is judged; a security gate refused its judge `cat secrets.txt`, then `cat ./secrets.txt` as a
    rephrase."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("denials blocked rephrase ")
        cls.p.write("backbone/guardrails.conf", cls.p.read("backbone/guardrails.conf") + SECRET_RULE)
        cls.p.judged_task("7.1")
        judge = {"session_id": "s-9", "agent_id": "judge-1", "agent_type": "judge", "tool_name": "Bash"}
        cls.p.hook("pre-tool-use", dict(judge, tool_input={"command": "cat secrets.txt"}))
        cls.p.hook("pre-tool-use", dict(judge, tool_input={"command": "cat ./secrets.txt"}))

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def test_report_json_counts_the_blocked_rephrase_once(self):
        group = self.p.json("report", "--json")["denials_by_task"]["7.1"]

        self.assertEqual((group["harness_refusals"], group["permission_denials"], group["rephrases"],
                          group["rephrases_blocked"]), (1, 0, 1, 1))

    def test_report_json_lists_the_refusal_and_the_blocked_rephrase(self):
        entries = self.p.json("report", "--json")["denials_by_task"]["7.1"]["entries"]

        self.assertEqual([(e["kind"], e["command"], e.get("blocked")) for e in entries],
                         [("block", "cat secrets.txt", None), ("rephrase", "cat ./secrets.txt", True)])

    def test_the_text_receipt_shows_the_blocked_rephrase_once(self):
        text = self.p.harness("receipt", "7.1").stdout

        self.assertIn("  - harness refusals: 1; by role: judge 1\n"
                      "  - permission denials: 0\n"
                      "  - rephrases: 1 (1 blocked); by role: judge 1\n"
                      "  - judge: harness refusal of Bash: cat secrets.txt: ", text)
        self.assertIn("  - judge: rephrase (same-command) of a refused Bash call: Bash cat ./secrets.txt (blocked)\n",
                      text)
        self.assertEqual(text.count("  - judge: "), 2)


class ReportAndReceipt(unittest.TestCase):
    """Task 7.1 is judged; its judge was refused a force push, and its reviewer was denied two reads and read one of
    the files with the Read tool."""

    @classmethod
    def setUpClass(cls):
        cls.p = Project("denials report ")
        cls.p.judged_task("7.1")
        cls.p.hook("pre-tool-use", {"session_id": "s-7", "agent_id": "judge-1", "agent_type": "judge",
                                    "tool_name": "Bash", "tool_input": {"command": FORCE_PUSH}})
        t = Transcript(cls.p.base / "reviewer.jsonl", "rr")
        t.bash("cat /etc/hosts", "denied", "Claude requested permissions to read from /etc/hosts, which is outside "
                                          "the project.")
        t.bash("cat CLAUDE.md", "denied", APPROVAL)
        t.read(cls.p.path / "CLAUDE.md")
        cls.p.hook("denial-sweep", {"hook_event_name": "SubagentStop", "session_id": "s-7", "agent_id": "rev-1",
                                    "agent_type": "reviewer", "agent_transcript_path": t.write(),
                                    "cwd": str(cls.p.path)}, check=True)

    @classmethod
    def tearDownClass(cls):
        cls.p.cleanup()

    def test_report_json_lists_the_tasks_entries(self):
        group = self.p.json("report", "--json")["denials_by_task"]["7.1"]

        self.assertEqual((group["harness_refusals"], group["permission_denials"], group["rephrases"],
                          group["rephrases_blocked"]), (1, 2, 1, 0))
        self.assertEqual(group["by_role"], {"judge": {"harness_refusals": 1},
                                            "reviewer": {"permission_denials": 2, "rephrases": 1}})
        self.assertEqual([(e["kind"], e["role"], e["tool"], e["command"]) for e in group["entries"]], [
            ("block", "judge", "Bash", FORCE_PUSH), ("permission-denied", "reviewer", "Bash", "cat /etc/hosts"),
            ("permission-denied", "reviewer", "Bash", "cat CLAUDE.md"),
            ("rephrase", "reviewer", "Read", str(self.p.path / "CLAUDE.md"))])
        self.assertEqual((group["entries"][3]["form"], group["entries"][3]["refused_command"]),
                         ("read-tool", "cat CLAUDE.md"))

    def test_the_text_report_shows_the_count_line_and_the_entries(self):
        text = self.p.harness("report").stdout

        self.assertIn("  denials and refusals by task:\n"
                      "    7.1: 1 harness refusal(s), 2 permission denial(s), 1 rephrase(s)\n", text)
        self.assertIn(" judge block Bash: %s: " % FORCE_PUSH, text)
        self.assertIn(" reviewer permission-denied Bash: cat CLAUDE.md: %s\n" % APPROVAL, text)

    def test_the_receipt_json_has_the_tasks_denials(self):
        denials = self.p.json("receipt", "7.1", "--json")["denials"]

        self.assertEqual((denials["harness_refusals"], denials["permission_denials"], denials["rephrases"]),
                         (1, 2, 1))
        self.assertEqual([e["kind"] for e in denials["entries"]],
                         ["block", "permission-denied", "permission-denied", "rephrase"])

    def test_the_text_receipt_lists_them_with_paths_outside_the_repository_hidden(self):
        text = self.p.harness("receipt", "7.1").stdout

        self.assertIn("\nDENIALS AND REFUSALS (what this task's agents were refused, and rephrasings, from this "
                      "checkout's event log)\n"
                      "  - harness refusals: 1; by role: judge 1\n"
                      "  - permission denials: 2; by role: reviewer 2\n"
                      "  - rephrases: 1; by role: reviewer 1\n"
                      "  - judge: harness refusal of Bash: %s: " % FORCE_PUSH, text)
        self.assertIn("  - reviewer: permission denial of Bash: cat <path>: Claude requested permissions to read from "
                      "<path>, which is outside the project.\n", text)
        self.assertIn("  - reviewer: rephrase (read-tool) of a refused Bash call: Read CLAUDE.md\n", text)
        self.assertNotIn("/etc/hosts", text)
        self.assertNotIn(str(self.p.base), text)


class ReceiptWithoutDenials(unittest.TestCase):
    def test_a_task_without_refusals_or_denials_has_none_recorded(self):
        p = Project("denials none ")
        self.addCleanup(p.cleanup)
        p.judged_task("8.1")

        text = p.harness("receipt", "8.1").stdout

        self.assertIn("DENIALS AND REFUSALS (what this task's agents were refused, and rephrasings, from this "
                      "checkout's event log)\n  - none recorded\n", text)


if __name__ == "__main__":
    unittest.main()
