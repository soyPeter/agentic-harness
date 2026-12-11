"""A judge's or reviewer's pass that is short or unread is not recorded, through the hooks, in throwaway projects.

Short: the judge's report gives a criterion of the spec no evidence line. Unread: the agent's own transcript shows no
look at the change, which is a git diff, show or log -p that prints the change's lines, or a read of a changed file.
Its own transcript is a subagent's, or the session's when a whole session plays the role (HARNESS_ROLE). The unread
check needs the whole transcript in Claude Code's format, so a pass it can't check that way is recorded as before.
Transcripts are written here in the shape Claude Code writes them.
"""
import json
import shlex
import unittest

from factory_fixture import Project, final_message

TASK = "7.1"
SEARCH = "def search(names, q):  # AC-7.1-1\n    return [n for n in names if q.lower() in n.lower()]\n"
TEST = "def test_contains():  # AC-7.1-1 AC-7.1-2 AC-7.1-3\n    assert True\n"
MORE_CRITERIA = """\
- AC-7.1-2 (REQ-7.1-1): Given customer "Ana", when searching "AN", then "Ana" is returned.
- AC-7.1-3 (REQ-7.1-1): Given customer "Bob", when searching "an", then nothing is returned.
"""
OUTCOMES = {
    "ran": {"permissionDecision": {"decision": "accept", "source": "config"}},
    "denied": {"toolDenialKind": "user-rejected",
               "permissionDecision": {"decision": "reject", "source": "config",
                                      "reasonCode": "bashMiss:no-rule-match"}},
    "refused": {"toolDenialKind": "permission-rule",
                "permissionDecision": {"decision": "reject", "source": "hook", "reasonType": "hook",
                                       "reasonCode": "hook:PreToolUse"}},
}
NOT_RECORDED = "pass for task 7.1 was not recorded"
JUDGE_PASS = "judge verdict for task 7.1: PASS"
LENS_PASS = "correctness review of task 7.1: PASS"
TRANSCRIPT_TAIL = 8 * 1024 * 1024


class Transcript(object):
    """A subagent's Claude Code transcript: its prompt, then tool calls each followed by its result."""

    def __init__(self, path):
        self.path = path
        self.entries = [{"type": "user", "timestamp": "2026-12-01T10:00:00.000Z",
                         "message": {"role": "user", "content": "Judge task 7.1."}}]

    def call(self, tool, tool_input, outcome="ran", **entry):
        call_id = "call-%d" % len(self.entries)
        self.entries.append(dict({"type": "assistant", "timestamp": "2026-12-01T10:00:01.000Z",
                                  "message": {"role": "assistant", "content": [
                                      {"type": "tool_use", "id": call_id, "name": tool, "input": tool_input}]}},
                                 **entry))
        self.entries.append(dict({"type": "user", "timestamp": "2026-12-01T10:00:02.000Z",
                                  "message": {"role": "user", "content": [
                                      {"type": "tool_result", "tool_use_id": call_id, "content": "ok",
                                       "is_error": outcome != "ran"}]}}, **dict(OUTCOMES[outcome], **entry)))
        return self

    def bash(self, command, outcome="ran", **entry):
        return self.call("Bash", {"command": command}, outcome, **entry)

    def read(self, path, outcome="ran"):
        return self.call("Read", {"file_path": str(path)}, outcome)

    def says(self, text):
        self.entries.append({"type": "assistant", "timestamp": "2026-12-01T10:00:03.000Z",
                             "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}})
        return self

    def write(self):
        self.path.write_text("".join(json.dumps(entry) + "\n" for entry in self.entries), encoding="utf-8")
        return str(self.path)


def criterion(number=1, **fields):
    return dict({"id": "AC-%s-%d" % (TASK, number), "met": True, "tests": ["test_contains"]}, **fields)


def judge_report(*criteria, **fields):
    return dict({"verdict": "pass", "task": TASK, "summary": "s", "findings": [],
                 "criteria": list(criteria) or [criterion(evidence="src/search.py:1")],
                 "tests": {"command": "true", "result": "passed"}}, **fields)


def lens_report(lens="correctness"):
    return {"task": TASK, "lens": lens, "verdict": "pass", "findings": [], "summary": "s"}


class Round(unittest.TestCase):
    """Task 7.1 is [WIP] on a spec that isn't committed yet, so its change is what differs from HEAD: CHANGE, staged.
    BEFORE was committed before the task started."""

    BEFORE = {}
    CHANGE = {"src/search.py": SEARCH, "tests/test_search.py": TEST}

    def setUp(self):
        self.p = Project("review substance ")
        self.addCleanup(self.p.cleanup)
        self.stage(self.BEFORE)
        self.p.commit("test: what the task starts from")
        self.p.write("backbone/specs/%s.md" % TASK, self.p.spec_text(TASK))
        self.p.add_task(TASK, "Customer search", "WIP")
        self.stage(self.CHANGE)
        self.transcripts = 0

    def stage(self, files):
        for name, text in sorted(files.items()):
            self.p.write(name, text)
            self.p.command("git", "add", name)

    def transcript(self):
        self.transcripts += 1
        return Transcript(self.p.base / ("agent-%d.jsonl" % self.transcripts))

    def unread(self):
        """The written transcript of an agent that read the spec and the project's rules, and nothing of the change."""
        return (self.transcript().read(self.p.path / "backbone/specs/7.1.md").bash("git status")
                .read(self.p.path / "CLAUDE.md").write())

    def reading(self, name):
        return self.transcript().read(self.p.path / name).write()

    def running(self, command):
        return self.transcript().bash(command).write()

    def stop(self, hook, agent, report, transcript_path=None, source=(), **env):
        """What the recorder tells the session when agent stops with report as its final message."""
        data = {"hook_event_name": "SubagentStop", "session_id": "s-main", "agent_id": agent + "-1",
                "agent_type": agent, "stop_hook_active": False, "cwd": str(self.p.path),
                "agent_transcript_path": transcript_path, "last_assistant_message": final_message(report)}
        return self.p.harness("hook", hook, *source, input=json.dumps(data), env=env).stdout

    def judge(self, report, transcript_path=None, **env):
        return self.stop("judge-stop", "judge", report, transcript_path, **env)

    def review(self, transcript_path=None, lens="correctness", **env):
        return self.stop("review-stop", "reviewer", lens_report(lens), transcript_path, **env)

    def recorded(self, kind):
        """The verdicts on record for the task, oldest first."""
        path = self.p.path / ("backbone/.verdicts/%s.%s.json" % (TASK, kind))
        return [entry["verdict"] for entry in json.loads(path.read_text(encoding="utf-8"))["history"]] \
            if path.exists() else []

    def refusals(self):
        return [{key: event.get(key) for key in ("agent", "task", "lens", "short", "unread")}
                for event in self.p.events("verdict-refused")]


class ShortJudgePass(Round):
    def test_a_pass_whose_criterion_has_no_evidence_line_is_not_recorded_and_names_it(self):
        out = self.judge(judge_report(criterion()), self.reading("src/search.py"))

        self.assertIn("the judge's " + NOT_RECORDED, out)
        self.assertIn("no evidence line for AC-7.1-1", out)
        self.assertIn("run the judge again", out)
        self.assertEqual(self.recorded("judge"), [])
        self.assertEqual(self.refusals(), [{"agent": "judge", "task": TASK, "lens": None, "short": ["AC-7.1-1"],
                                            "unread": None}])

    def test_blank_evidence_is_no_evidence_line(self):
        out = self.judge(judge_report(criterion(evidence=" \n\t")), self.reading("src/search.py"))

        self.assertIn("no evidence line for AC-7.1-1", out)
        self.assertEqual(self.recorded("judge"), [])

    def test_every_criterion_without_evidence_is_named_and_no_other(self):
        spec = self.p.spec_text(TASK).replace("\n\n## Non-functional", "\n" + MORE_CRITERIA + "\n## Non-functional")
        self.p.write("backbone/specs/7.1.md", spec)
        report = judge_report(criterion(1, evidence="src/search.py:1"), criterion(2), criterion(3, evidence=""))

        out = self.judge(report, self.reading("src/search.py"))

        self.assertIn("no evidence line for AC-7.1-2, AC-7.1-3", out)
        self.assertEqual(self.recorded("judge"), [])
        self.assertEqual([event["short"] for event in self.refusals()], [["AC-7.1-2", "AC-7.1-3"]])

    def test_a_short_pass_spends_no_test_run(self):
        self.judge(judge_report(criterion()), self.reading("src/search.py"))
        after_short = len(self.p.events("tests-run"))

        self.judge(judge_report(), self.reading("src/search.py"))

        self.assertEqual((after_short, len(self.p.events("tests-run"))), (0, 1))

    def test_a_fail_without_evidence_is_recorded_as_a_fail(self):
        report = judge_report(criterion(met=False), verdict="fail")

        out = self.judge(report, self.unread())

        self.assertIn("judge verdict for task 7.1: FAIL", out)
        self.assertEqual(self.recorded("judge"), ["fail"])
        self.assertEqual(self.refusals(), [])


class UnreadPass(Round):
    def test_a_judge_pass_that_never_looked_at_the_change_is_not_recorded_and_names_its_files(self):
        out = self.judge(judge_report(), self.unread())

        self.assertIn("the judge's " + NOT_RECORDED, out)
        self.assertIn("no look at the change (src/search.py, tests/test_search.py)", out)
        self.assertIn("run the judge again", out)
        self.assertEqual(self.recorded("judge"), [])
        self.assertEqual(self.refusals(), [{"agent": "judge", "task": TASK, "lens": None, "short": None,
                                            "unread": ["src/search.py", "tests/test_search.py"]}])

    def test_a_lens_pass_that_never_looked_at_the_change_is_not_recorded_and_names_its_files(self):
        out = self.review(self.unread(), "structure")

        self.assertIn("the structure review's " + NOT_RECORDED, out)
        self.assertIn("no look at the change (src/search.py, tests/test_search.py)", out)
        self.assertIn("run the structure review again", out)
        self.assertEqual(self.recorded("review"), [])
        self.assertEqual(self.refusals(), [{"agent": "reviewer", "task": TASK, "lens": "structure", "short": None,
                                            "unread": ["src/search.py", "tests/test_search.py"]}])

    def test_a_short_and_unread_judge_pass_is_one_refusal_that_names_both(self):
        out = self.judge(judge_report(criterion()), self.unread())

        self.assertIn("no evidence line for AC-7.1-1", out)
        self.assertIn("no look at the change (src/search.py, tests/test_search.py)", out)
        self.assertEqual(self.recorded("judge"), [])
        self.assertEqual(self.refusals(), [{"agent": "judge", "task": TASK, "lens": None, "short": ["AC-7.1-1"],
                                            "unread": ["src/search.py", "tests/test_search.py"]}])

    def test_a_command_that_prints_none_of_the_changes_lines_is_no_look(self):
        for command in ("git diff --stat", "git diff --stat HEAD", "git diff HEAD --shortstat", "git diff --numstat",
                        "git --no-pager diff --name-only HEAD", "git diff --name-status HEAD", "git show --stat HEAD",
                        "git show --summary", "git show -s HEAD", "git show --no-patch HEAD", "git diff --quiet",
                        "git diff --raw HEAD", "git diff --dirstat HEAD", "git diff --compact-summary",
                        "GIT_PAGER=cat git diff --stat", "git log --stat -3", "git log --oneline", "git status",
                        "cat CLAUDE.md", "ls src"):
            with self.subTest(command=command):
                out = self.review(self.running(command))

                self.assertIn("the correctness review's " + NOT_RECORDED, out)
        self.assertEqual(self.recorded("review"), [])

    def test_a_refused_or_denied_call_is_no_look(self):
        changed = str(self.p.path / "src/search.py")
        transcript = (self.transcript().bash("git diff HEAD", "refused").bash("cat src/search.py", "denied")
                      .read(changed, "denied").call("Grep", {"pattern": "search", "path": changed}, "refused"))

        out = self.judge(judge_report(), transcript.write())

        self.assertIn("no look at the change (src/search.py, tests/test_search.py)", out)
        self.assertEqual(self.recorded("judge"), [])

    def test_the_refusal_names_ten_changed_files_and_counts_the_rest(self):
        self.stage({"src/part%02d.py" % n: "VALUE = %d\n" % n for n in range(11)})

        out = self.review(self.unread())

        self.assertIn("src/part08.py, src/part09.py and 3 more)", out)
        self.assertEqual([event["unread"] for event in self.refusals()],
                         [["src/part%02d.py" % n for n in range(10)]])


class ReadPass(Round):
    def test_a_judge_pass_with_evidence_and_a_read_of_a_changed_file_is_recorded(self):
        out = self.judge(judge_report(), self.reading("tests/test_search.py"))

        self.assertIn(JUDGE_PASS, out)
        self.assertEqual(self.recorded("judge"), ["pass"])
        self.assertEqual(self.refusals(), [])

    def test_a_lens_pass_with_a_read_of_a_changed_file_is_recorded(self):
        out = self.review(self.reading("src/search.py"), "lean")

        self.assertIn("lean review of task 7.1: PASS", out)
        self.assertEqual(self.recorded("review"), ["pass"])
        self.assertEqual(self.refusals(), [])

    def test_each_of_these_commands_is_a_look_at_the_change(self):
        root = shlex.quote(str(self.p.path))
        commands = ("git diff", "git diff HEAD", "git --no-pager diff HEAD", "git -C %s diff HEAD" % root,
                    "git -c core.pager=cat show HEAD", "git diff --stat -p HEAD", "git diff --name-only --patch",
                    "git log -p -3", "git log --patch", "git log --stat -u", "git status && git diff HEAD | head -200",
                    "GIT_PAGER=cat git diff HEAD", "PAGER=cat git show HEAD", "env GIT_PAGER=cat git diff",
                    "timeout 60 git diff HEAD", "git show -s -p HEAD", "cat src/search.py",
                    "sed -n 1,20p tests/test_search.py", "cd %s && wc -l src/search.py" % root)
        for command in commands:
            with self.subTest(command=command):
                out = self.review(self.running(command))

                self.assertIn(LENS_PASS, out)
        self.assertEqual(self.recorded("review"), ["pass"] * len(commands))

    def test_a_grep_in_a_changed_file_is_a_look_at_the_change(self):
        transcript = self.transcript().call("Grep", {"pattern": "lower", "path": str(self.p.path / "src/search.py")})

        out = self.review(transcript.write())

        self.assertIn(LENS_PASS, out)

    def test_one_look_among_other_calls_is_enough(self):
        transcript = (self.transcript().read(self.p.path / "CLAUDE.md").bash("git diff HEAD").bash("git diff --stat")
                      .bash("cat src/search.py", "denied"))

        out = self.judge(judge_report(), transcript.write())

        self.assertIn(JUDGE_PASS, out)


class TinyDocsChange(Round):
    """The whole change is one file under docs/; the test that names the criterion was there before the task."""

    BEFORE = {"tests/test_search.py": TEST}
    CHANGE = {"docs/guide.md": "# Guide\n\nSearch ignores case.\n"}

    def test_an_honest_one_line_judge_pass_after_a_single_git_diff_is_recorded(self):
        report = judge_report(criterion(evidence="docs/guide.md:3"), summary="The guide says search ignores case.")

        out = self.judge(report, self.running("git diff HEAD"))

        self.assertIn(JUDGE_PASS, out)
        self.assertEqual(self.recorded("judge"), ["pass"])

    def test_an_honest_lens_pass_without_findings_after_one_read_is_recorded(self):
        out = self.review(self.reading("docs/guide.md"))

        self.assertIn(LENS_PASS, out)
        self.assertEqual(self.recorded("review"), ["pass"])

    def test_a_pass_that_never_looked_at_the_one_file_is_not_recorded(self):
        out = self.review(self.unread())

        self.assertIn("no look at the change (docs/guide.md)", out)
        self.assertEqual(self.recorded("review"), [])


class ChangeOnlyUnderBackbone(Round):
    BEFORE = {"tests/test_search.py": TEST}
    CHANGE = {}

    def test_a_pass_is_recorded_when_no_file_outside_backbone_changed(self):
        out = self.review(self.running("git status"))

        self.assertIn(LENS_PASS, out)
        self.assertEqual(self.refusals(), [])


class TranscriptThatCannotBeChecked(Round):
    """The unread check applies only where the recorder sees the agent's whole transcript in Claude Code's format."""

    def test_a_judge_pass_with_evidence_is_recorded_without_a_transcript(self):
        out = self.judge(judge_report())

        self.assertIn(JUDGE_PASS, out)

    def test_a_lens_pass_is_recorded_without_a_transcript(self):
        out = self.review()

        self.assertIn(LENS_PASS, out)

    def test_a_pass_is_recorded_when_the_transcript_file_is_missing(self):
        out = self.judge(judge_report(), str(self.p.base / "missing.jsonl"))

        self.assertIn(JUDGE_PASS, out)

    def test_a_judge_pass_from_codex_is_recorded_whatever_its_transcript_holds(self):
        out = self.stop("subagent-stop", "judge", judge_report(), self.unread(), source=("--from", "codex"))

        self.assertIn(JUDGE_PASS, out)
        self.assertEqual(self.recorded("judge"), ["pass"])

    def test_a_lens_pass_from_opencode_is_recorded_whatever_its_transcript_holds(self):
        out = self.stop("subagent-stop", "reviewer", lens_report(), self.unread(), source=("--from", "opencode"))

        self.assertIn(LENS_PASS, out)

    def test_a_pass_is_recorded_when_the_transcript_has_no_assistant_entry(self):
        out = self.judge(judge_report(), self.transcript().write())

        self.assertIn(JUDGE_PASS, out)

    def test_a_pass_is_recorded_when_the_transcript_is_longer_than_the_tail_the_recorder_reads(self):
        transcript = self.transcript().read(self.p.path / "src/search.py").says("x" * TRANSCRIPT_TAIL)

        out = self.judge(judge_report(), transcript.bash("git status").write())

        self.assertIn(JUDGE_PASS, out)

    def test_a_short_judge_pass_from_codex_is_still_refused(self):
        out = self.stop("subagent-stop", "judge", judge_report(criterion()), source=("--from", "codex"))

        self.assertIn("no evidence line for AC-7.1-1", out)
        self.assertEqual(self.recorded("judge"), [])


class RoleSession(Round):
    """Under the coordinator a whole session plays the role (HARNESS_ROLE): its Stop hook runs the role's recorder,
    and the role's own transcript is the session's."""

    def session_stop(self, role, report, transcript_path):
        """What the recorder tells a session that plays role when it stops with report as its final message."""
        data = {"hook_event_name": "Stop", "session_id": "s-role", "stop_hook_active": False, "cwd": str(self.p.path),
                "transcript_path": transcript_path, "last_assistant_message": final_message(report)}
        return self.p.harness("hook", "stop", input=json.dumps(data), env={"HARNESS_ROLE": role}).stdout

    def test_a_judge_session_that_never_looked_at_the_change_is_not_recorded(self):
        out = self.session_stop("judge", judge_report(), self.unread())

        self.assertIn("the judge's " + NOT_RECORDED, out)
        self.assertIn("no look at the change (src/search.py, tests/test_search.py)", out)
        self.assertEqual(self.recorded("judge"), [])
        self.assertEqual(self.refusals(), [{"agent": "judge", "task": TASK, "lens": None, "short": None,
                                            "unread": ["src/search.py", "tests/test_search.py"]}])

    def test_a_reviewer_session_that_never_looked_at_the_change_is_not_recorded(self):
        out = self.session_stop("reviewer", lens_report("lean"), self.unread())

        self.assertIn("the lean review's " + NOT_RECORDED, out)
        self.assertEqual(self.recorded("review"), [])
        self.assertEqual(self.refusals(), [{"agent": "reviewer", "task": TASK, "lens": "lean", "short": None,
                                            "unread": ["src/search.py", "tests/test_search.py"]}])

    def test_a_judge_session_that_looked_at_the_change_is_recorded(self):
        out = self.session_stop("judge", judge_report(), self.running("git diff HEAD"))

        self.assertIn(JUDGE_PASS, out)
        self.assertEqual(self.recorded("judge"), ["pass"])

    def test_a_reviewer_session_that_looked_at_the_change_is_recorded(self):
        out = self.session_stop("reviewer", lens_report(), self.reading("src/search.py"))

        self.assertIn(LENS_PASS, out)
        self.assertEqual(self.recorded("review"), ["pass"])

    def test_a_judge_session_with_a_short_report_is_refused_as_short(self):
        out = self.session_stop("judge", judge_report(criterion()), self.reading("src/search.py"))

        self.assertIn("no evidence line for AC-7.1-1", out)
        self.assertEqual(self.recorded("judge"), [])
        self.assertEqual([(event["short"], event["unread"]) for event in self.refusals()], [(["AC-7.1-1"], None)])

    def test_a_look_by_a_subagent_kept_in_the_sessions_transcript_is_not_the_sessions_own(self):
        transcript = self.transcript().bash("git status").bash("git diff HEAD", isSidechain=True)

        out = self.session_stop("judge", judge_report(), transcript.write())

        self.assertIn("no look at the change (src/search.py, tests/test_search.py)", out)
        self.assertEqual(self.recorded("judge"), [])


class JudgeGateOff(Round):
    def test_a_short_and_unread_judge_pass_is_recorded(self):
        out = self.judge(judge_report(criterion()), self.unread(), HARNESS_JUDGE_GATE="off")

        self.assertIn(JUDGE_PASS, out)
        self.assertEqual(self.refusals(), [])

    def test_an_unread_lens_pass_is_recorded(self):
        out = self.review(self.unread(), HARNESS_JUDGE_GATE="off")

        self.assertIn(LENS_PASS, out)
        self.assertEqual(self.refusals(), [])


if __name__ == "__main__":
    unittest.main()
