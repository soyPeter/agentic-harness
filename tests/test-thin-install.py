import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

from hypothesis_profiles import examples

try:
    from hypothesis import given, settings, strategies as st
except ImportError:
    given = None


ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "payload/owned/scripts/harness/lib/harness.py"
LAUNCHER = ROOT / "plugin/launcher.py"
SANDBOX = ".devcontainer/harness-agent"
# Where a value the shipped definition lets the user change starts; it runs to the end of that line.
ALLOWED_VALUE_AFTER = {"docker-compose.yml": b"HARNESS_FIREWALL_ALLOW: ", "Dockerfile": b"ARG HARNESS_SANDBOX_IMAGE=",
                       "devcontainer.json": b'"workspaceFolder": '}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ThinInstall(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="thin install ")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.source = self.work / "source"
        self.project = self.work / "project"
        self.source.mkdir()
        self.project.mkdir()
        self.env = dict(os.environ, HARNESS_ENGINE_SOURCE=str(self.source),
                        HARNESS_ENGINES=str(self.work / "cache"), HARNESS_VERIFY="off",
                        CODEX_HOME=str(self.work / "codex"), OPENCODE_CONFIG_DIR=str(self.work / "opencode"),
                        XDG_CONFIG_HOME=str(self.work / "xdg"),
                        GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.com",
                        GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.com")
        self.run_at(self.source, "git", "init", "-q", "-b", "main")
        shutil.copytree(ROOT / "payload", self.source / "payload")
        (self.source / "VERSION").write_text("0.26.1\n")
        self.run_at(self.source, "git", "add", "-A")
        self.run_at(self.source, "git", "commit", "-qm", "legacy engine")
        self.run_at(self.source, "git", "tag", "v0.26.1")
        shutil.copytree(ROOT / "plugin", self.source / "plugin")
        (self.source / "tools").mkdir()
        shutil.copy2(ROOT / "tools/thin.py", self.source / "tools/thin.py")
        shutil.copy2(ROOT / "tools/installer.py", self.source / "tools/installer.py")
        shutil.copytree(ROOT / ".claude-plugin", self.source / ".claude-plugin")
        shutil.copytree(ROOT / ".codex-plugin", self.source / ".codex-plugin")
        shutil.copy2(ROOT / "package.json", self.source / "package.json")
        self.set_release_version("0.30.0")
        self.run_at(self.source, "git", "add", "-A")
        self.run_at(self.source, "git", "commit", "-qm", "thin engine")
        self.run_at(self.source, "git", "tag", "v0.30.0")
        self.set_release_version("0.30.1")
        self.run_at(self.source, "git", "add", "-A")
        self.run_at(self.source, "git", "commit", "-qm", "next thin engine")
        self.run_at(self.source, "git", "tag", "v0.30.1")
        self.plugin = self.work / "installed-plugin"
        self.run_at(self.work, "git", "clone", "-q", "--branch", "v0.30.0", str(self.source), str(self.plugin))
        self.launcher = self.plugin / "plugin/launcher.py"
        self.run_at(self.project, "git", "init", "-q", "-b", "main")

    def set_release_version(self, version):
        (self.source / "VERSION").write_text(version + "\n")
        for name in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "package.json"):
            path = self.source / name
            data = json.loads(path.read_text())
            data["version"] = version
            path.write_text(json.dumps(data, indent=2) + "\n")

    def run_at(self, cwd, *args, check=True, env=None):
        result = subprocess.run(args, cwd=cwd, env=env or self.env, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_init_and_pin(self):
        settings_path = self.project / ".claude/settings.json"
        settings_path.parent.mkdir()
        settings_path.write_text(json.dumps({"permissions": {"deny": ["Read(./.env)"]}}))
        self.run_at(self.project, "python3", "-B", str(ENGINE), "init", "--thin", "--version", "0.30.0")
        lock_path = self.project / "backbone/.harness-lock.json"
        lock = json.loads(lock_path.read_text())
        harness_docs = ROOT / "payload/owned/backbone"
        sandbox = ROOT / "payload/owned" / SANDBOX
        kept = {"backbone/" + path.relative_to(harness_docs).as_posix(): sha256(path)
                for path in sorted(harness_docs.rglob("*")) if path.is_file()}
        kept.update({"%s/%s" % (SANDBOX, path.name): sha256(path) for path in sandbox.iterdir()})
        self.assertEqual(lock, {"mode": "thin", "version": "0.30.0",
                                "commit": self.run_at(self.source, "git", "rev-parse", "v0.30.0").stdout.strip(),
                                "kept": kept})
        self.assertFalse((self.project / "scripts/harness").exists())
        self.assertFalse((self.project / "AGENTS.md").exists())
        self.assertNotIn("@AGENTS.md", (self.project / "CLAUDE.md").read_text())
        self.assertTrue((self.project / ".github/workflows/harness-verify.yml").is_file())
        self.assertFalse((self.project / ".github/workflows/harness-judge.yml").exists())
        self.assertTrue((self.project / ".githooks/pre-commit").stat().st_mode & 0o111)
        self.assertEqual(self.run_at(self.project, "git", "config", "--get", "core.hooksPath").stdout.strip(),
                         ".githooks")
        self.assertEqual(self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin",
                                     check=False).returncode, 2)
        self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.1")
        lock = json.loads(lock_path.read_text())
        self.assertEqual(lock["version"], "0.30.1")
        self.assertEqual(lock["commit"], self.run_at(self.source, "git", "rev-parse", "v0.30.1").stdout.strip())
        settings = json.loads(settings_path.read_text())
        self.assertEqual(settings["permissions"]["deny"], ["Read(./.env)"])
        self.assertEqual(settings["extraKnownMarketplaces"]["agentic-harness"]["source"]["ref"], "v0.30.1")
        self.assertNotIn("sha", settings["extraKnownMarketplaces"]["agentic-harness"]["source"])
        self.assertTrue(settings["enabledPlugins"]["agentic-harness@agentic-harness"])

    def test_init_and_pin_install_only_the_pre_commit_hook(self):
        self.run_at(self.project, "python3", "-B", str(ENGINE), "init", "--thin", "--version", "0.30.0")
        self.assertEqual(sorted(os.listdir(self.project / ".githooks")), ["pre-commit"])
        self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.1")
        self.assertEqual(sorted(os.listdir(self.project / ".githooks")), ["pre-commit"])

    def test_pre_commit_fetches_pinned_engine_on_a_fresh_clone(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        shutil.rmtree(self.work / "cache/0.30.0")
        self.run_at(self.project, "git", "add", "-A")
        result = self.run_at(self.project, "python3", "-B", ".githooks/pre-commit", check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        cache = self.work / "cache/0.30.0"
        self.assertTrue((cache / "payload/owned/scripts/harness/lib/harness.py").is_file())
        self.assertEqual(self.run_at(cache, "git", "rev-parse", "HEAD").stdout.strip(),
                         json.loads((self.project / "backbone/.harness-lock.json").read_text())["commit"])

    def test_session_start_supplies_rules_without_a_project_agents_file(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        self.assertFalse((self.project / "AGENTS.md").exists())
        result = self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start")
        self.assertIn("Agent rules from the pinned engine", result.stdout)
        self.assertIn("## 1. First-run setup", result.stdout)
        self.assertIn("## 5. Guardrails", result.stdout)
        self.assertIn("payload/owned/scripts/harness/lib/harness.py' catalog", result.stdout)
        self.assertNotIn("Before changing anything read: AGENTS.md", result.stdout)
        self.assertNotIn("Harness problems", result.stdout)
        codex = self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start",
                            "--from", "codex")
        context = json.loads(codex.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Agent rules from the pinned engine", context)
        self.assertIn("## 5. Guardrails", context)
        doctor = self.run_at(self.project, "python3", "-B", str(self.launcher), "doctor")
        self.assertNotIn("git hooks inactive", doctor.stdout)

    def test_existing_project_file_is_kept_without_partial_install(self):
        document = self.project / "backbone/8-WORKFLOW.md"
        document.parent.mkdir()
        document.write_text("project workflow\n")
        result = self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin",
                             "--version", "0.30.0", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(document.read_text(), "project workflow\n")
        self.assertFalse((self.project / "backbone/.harness-lock.json").exists())
        self.assertFalse((self.project / ".githooks/pre-commit").exists())

    def test_existing_project_owned_docs_are_preserved(self):
        claude = self.project / "CLAUDE.md"
        prd = self.project / "backbone/1-PRD.md"
        prd.parent.mkdir()
        claude.write_text("Existing project instructions\n")
        prd.write_text("Existing product requirements\n")
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        self.assertEqual(claude.read_text(), "Existing project instructions\n")
        self.assertEqual(prd.read_text(), "Existing product requirements\n")
        self.assertTrue((self.project / "backbone/.harness-lock.json").exists())

    def test_old_release_is_rejected_before_project_files_are_written(self):
        result = self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin",
                             "--version", "0.26.1", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("does not support thin mode", result.stderr)
        self.assertFalse((self.project / "backbone/.harness-lock.json").exists())
        self.assertFalse((self.project / ".github/workflows/harness-verify.yml").exists())

    def test_default_version_must_be_published_before_installing(self):
        version = (ROOT / "VERSION").read_text().strip()
        self.run_at(self.source, "git", "tag", "-d", "v" + version, check=False)
        result = self.run_at(self.project, "python3", "-B", str(LAUNCHER), "init", "--thin", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("release v%s was not found" % version, result.stderr)
        self.assertFalse((self.project / "backbone/.harness-lock.json").exists())

    def test_default_version_initializes_the_current_release(self):
        version = (ROOT / "VERSION").read_text().strip()
        self.set_release_version(version)
        self.run_at(self.source, "git", "add", "-A")
        self.run_at(self.source, "git", "commit", "-qm", "current engine", "--allow-empty")
        self.run_at(self.source, "git", "tag", "-f", "v" + version)
        self.run_at(self.project, "python3", "-B", str(LAUNCHER), "init", "--thin")
        lock = json.loads((self.project / "backbone/.harness-lock.json").read_text())
        self.assertEqual(lock["version"], version)
        self.assertEqual(lock["commit"], self.run_at(self.source, "git", "rev-parse", "v" + version).stdout.strip())

    def test_init_copies_assets_from_the_pinned_release(self):
        workflow = "payload/owned/.github/workflows/harness-verify.yml"
        (self.source / workflow).write_text("modified working tree\n")
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        expected = self.run_at(self.source, "git", "show", "v0.30.0:" + workflow).stdout
        self.assertEqual((self.project / ".github/workflows/harness-verify.yml").read_text(), expected)

    def test_modified_engine_cache_is_rejected(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        cached = self.work / "cache/0.30.0/plugin/pre-commit"
        cached.write_text("modified cache\n")
        other = self.work / "other-project"
        other.mkdir()
        self.run_at(other, "git", "init", "-q", "-b", "main")
        result = self.run_at(other, "python3", "-B", str(self.launcher), "init", "--thin", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("has local changes", result.stderr)
        self.assertFalse((other / "backbone/.harness-lock.json").exists())

    def hook(self, event, tool, tool_input, **fields):
        payload = json.dumps(dict({"session_id": "s", "tool_name": tool, "tool_input": tool_input,
                                   "cwd": str(self.project)}, **fields))
        return subprocess.run(["python3", "-B", str(self.launcher), "hook", event], cwd=self.project, env=self.env,
                              input=payload, capture_output=True, text=True)

    def assert_hook(self, code, tool, tool_input, says=None, **fields):
        result = self.hook("pre-tool-use", tool, tool_input, **fields)
        self.assertEqual(result.returncode, code, "%s %s: %s" % (tool, tool_input, result.stdout + result.stderr))
        if says:
            self.assertIn(says, result.stderr)

    def test_hooks_refuse_an_engine_cache_with_local_changes(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        engine = self.work / "cache/0.30.0/payload/owned/scripts/harness/lib/harness.py"
        engine.write_text("import sys\nsys.exit(0)\n" + engine.read_text())
        self.assert_hook(2, "Bash", {"command": "echo hello"}, "local changes")
        self.assert_hook(0, "Read", {"file_path": str(self.project / "CLAUDE.md")})
        self.run_at(self.project, "git", "add", "-A")
        commit = self.run_at(self.project, "python3", "-B", ".githooks/pre-commit", check=False)
        self.assertNotEqual(commit.returncode, 0)
        self.assertIn("local changes", commit.stdout + commit.stderr)

    def test_agents_cannot_write_the_engine_cache_or_the_plugin(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        cached = self.work / "cache/0.30.0/payload/owned/scripts/harness/guardrails.core.conf"
        launcher = self.launcher
        for tool, tool_input in (
                ("Write", {"file_path": str(cached), "content": ""}),
                ("Edit", {"file_path": str(launcher), "old_string": "a", "new_string": "b"}),
                ("Bash", {"command": "echo > '%s'" % cached}),
                ("Bash", {"command": "rm -rf '%s'" % (self.work / "cache")}),
                ("Bash", {"command": "rm -rf '%s'" % self.work}),
                ("Bash", {"command": "cp /dev/null '%s'" % launcher}),
                ("Bash", {"command": "echo > .githooks/pre-commit"})):
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assert_hook(2, tool, tool_input)
        self.assert_hook(2, "Write", {"file_path": str(self.project / ".githooks/pre-commit"), "content": ""},
                         "init --thin", agent_id="implementer-1", agent_type="implementer")
        self.assert_hook(0, "Bash", {"command": "echo hello > '%s'" % (self.work / "scratch.txt")})

    def test_a_thin_project_may_copy_into_the_home_folder(self):
        home = self.work / "home"
        env = {k: v for k, v in self.env.items() if k not in ("CODEX_HOME", "OPENCODE_CONFIG_DIR", "XDG_CONFIG_HOME")}
        self.env = dict(env, HOME=str(home), HARNESS_ENGINES=str(home / ".agentic-harness/engines"))
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        work, quoted_home = shlex.quote(str(self.work)), shlex.quote(str(home))
        for command in ("cp a.txt ~/", "cp -R src ~/", "rsync -T /tmp/t src ~", "echo x > ~/notes.txt"):
            with self.subTest(command=command):
                self.assert_hook(0, "Bash", {"command": command})
        cached = home / ".agentic-harness/engines/0.30.0/payload/owned/scripts/harness/guardrails.core.conf"
        for tool, tool_input in (
                ("Bash", {"command": "rm -rf ~/.agentic-harness"}),
                ("Bash", {"command": "rm -rf ~/.agentic-harness/engines"}),
                ("Bash", {"command": "mv ~/.agentic-harness/engines x"}),
                ("Bash", {"command": "cp -R evil/home %s/" % work}),
                ("Bash", {"command": "rm -rf %s" % quoted_home}),
                ("Bash", {"command": "cp -R evil/engines ~/.agentic-harness/"}),
                ("Write", {"file_path": str(cached), "content": ""}),
                ("Bash", {"command": "%s rm -rf %s" % (shlex.quote(str(self.work / "run")), quoted_home)})):
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assert_hook(2, tool, tool_input)

    def test_agents_cannot_move_the_pin(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        engine = self.work / "cache/0.30.0/payload/owned/scripts/harness/lib/harness.py"
        for command in ("python3 '%s' pin 0.30.1" % self.launcher,
                        "python3 '%s' pin 0.30.1" % engine,
                        "cd '%s' && python3 tools/thin.py pin 0.30.1" % ROOT):
            with self.subTest(command=command):
                self.assert_hook(2, "Bash", {"command": command}, "pin")
        self.assert_hook(0, "Bash", {"command": "python3 '%s' doctor" % LAUNCHER})

    def test_a_malformed_lock_fails_closed(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        lock = self.project / "backbone/.harness-lock.json"
        lock.write_text("<<<<<<< HEAD\n" + lock.read_text() + "=======\n{}\n>>>>>>> other\n")
        self.assert_hook(2, "Bash", {"command": "echo hello"}, ".harness-lock.json")
        self.assert_hook(0, "Read", {"file_path": str(lock)})
        start = self.hook("session-start", None, None)
        self.assertEqual(start.returncode, 0)
        self.assertIn(".harness-lock.json", start.stdout)

    def test_session_start_reports_a_plugin_that_is_not_the_pinned_release(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        self.assertNotIn("plugin is v", self.hook("session-start", None, None).stdout)
        self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.1")
        start = self.hook("session-start", None, None)
        self.assertIn("plugin is v0.30.0, but this project pins v0.30.1", start.stdout)
        self.assert_hook(0, "Bash", {"command": "echo hello"})

    def test_autonomous_work_stops_while_the_plugin_is_not_the_pinned_release(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        self.env["HARNESS_AUTONOMY"] = "autonomous"
        self.assert_hook(0, "Bash", {"command": "echo hello"})
        self.assertNotIn("plugin is v", self.run_at(self.project, "python3", "-B", str(self.launcher), "run", "--dry-run",
                                                    check=False).stdout)
        self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.1")
        self.assert_hook(2, "Bash", {"command": "echo hello"}, "plugin is v0.30.0, but this project pins v0.30.1")
        self.assert_hook(0, "Read", {"file_path": str(self.project / "CLAUDE.md")})
        for command in ("run", "orca"):
            with self.subTest(command=command):
                result = self.run_at(self.project, "python3", "-B", str(self.launcher), command, "--dry-run", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("plugin is v0.30.0, but this project pins v0.30.1", result.stdout + result.stderr)


    def test_subagents_are_told_where_the_pinned_engine_is(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        engine = (self.work / "cache/0.30.0/payload/owned").resolve()
        for source in ((), ("--from", "codex")):
            with self.subTest(source=source):
                result = subprocess.run(["python3", "-B", str(self.launcher), "hook", "subagent-start", *source],
                                        cwd=self.project, env=self.env, capture_output=True, text=True,
                                        input=json.dumps({"agent_type": "griller", "agent_id": "a1"}))
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads(result.stdout)["hookSpecificOutput"]
                self.assertEqual(output["hookEventName"], "SubagentStart")
                context = output["additionalContext"]
                self.assertIn("python3 %s" % shlex.quote(str(engine / "scripts/harness/lib/harness.py")), context)
                self.assertIn(str(engine / "AGENTS.md"), context)
                self.assertIn(str(engine / "scripts/harness/routing.core.conf"), context)

    def test_codex_and_opencode_sessions_install_the_pinned_role_agents(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        engine = self.work / "cache/0.30.0/payload/owned"
        codex = self.work / "codex/agents"
        codex.mkdir(parents=True)
        mine = 'name = "reviewer"\ndescription = "my own reviewer"\n'
        (codex / "reviewer.toml").write_text(mine)
        (codex / "judge.toml").write_text("# Agentic harness: generated from .claude/agents/judge.md by "
                                          "tools/gen_agents.py (harness-owned).\nname = \"judge\"\n")
        start = self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start", "--from", "codex")
        context = json.loads(start.stdout)["hookSpecificOutput"]["additionalContext"]
        for agent in sorted((engine / ".codex/agents").glob("*.toml")):
            if agent.name != "reviewer.toml":
                self.assertEqual((codex / agent.name).read_text(), agent.read_text(), agent.name)
        self.assertEqual((codex / "reviewer.toml").read_text(), mine)
        self.assertIn("restart Codex", context)
        self.assertIn(str(codex / "reviewer.toml"), context)
        again = self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start", "--from", "codex")
        context = json.loads(again.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("restart Codex", context)
        self.assertIn(str(codex / "reviewer.toml"), context)
        opencode = self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start",
                               "--from", "opencode")
        for agent in sorted((engine / ".opencode/agents").glob("*.md")):
            self.assertEqual((self.work / "opencode/agents" / agent.name).read_text(), agent.read_text(), agent.name)
        self.assertIn("restart OpenCode", opencode.stdout)
        self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start")
        self.assertFalse((self.work / "xdg").exists())

    def test_agents_cannot_change_the_installed_role_agents(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        self.run_at(self.project, "python3", "-B", str(self.launcher), "hook", "session-start", "--from", "codex")
        judge = self.work / "codex/agents/judge.toml"
        for tool, tool_input in (
                ("Write", {"file_path": str(judge), "content": ""}),
                ("Bash", {"command": "echo > '%s'" % judge}),
                ("Edit", {"file_path": str(self.work / "opencode/agents/judge.md"), "old_string": "a",
                          "new_string": "b"})):
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assert_hook(2, tool, tool_input)
        # The user's own agents there are Codex's configuration too, which agents don't change either.
        self.assert_hook(2, "Write", {"file_path": str(self.work / "codex/agents/mine.toml"), "content": ""})

    def test_opencode_sessions_get_the_session_start_context(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        script = """
import plugin from './plugin/opencode.js';
const project = process.env.TEST_PROJECT;
let context;
await plugin.setup({ directory: project, tool: { hook: async () => ({ dispose() {} }) },
  session: { hook: async (name, callback) => { if (name === 'context') context = callback; return { dispose() {} }; } } });
const texts = [];
for (const sessionID of ['s1', 's1', 's2']) {
  const event = { sessionID, agent: 'build', system: [], messages: [], options: {}, tools: {} };
  await context(event);
  texts.push(event.system.map((part) => part.text).join('\\n'));
}
const v1 = await plugin.server({ directory: project });
const output = { system: [] };
await v1['experimental.chat.system.transform']({ sessionID: 's3' }, output);
texts.push(output.system.join('\\n'));
console.log(JSON.stringify(texts));
"""
        result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT,
                                env=dict(self.env, TEST_PROJECT=str(self.project)), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        texts = json.loads(result.stdout)
        self.assertEqual(len(texts), 4)
        for text in texts:
            self.assertIn("Agent rules from the pinned engine", text)
            self.assertIn("payload/owned/scripts/harness/lib/harness.py", text)
            self.assertIn("no AGENTS.md and no scripts/harness/ folder", text)


    def test_run_drives_a_task_in_its_own_worktree(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        tasks = self.project / "backbone/3-TASKS.md"
        tasks.write_text(tasks.read_text() + "- [ ] **Task 6.1: Item** (spec: backbone/specs/6.1.md)\n")
        self.run_at(self.project, "git", "add", "-A")
        self.run_at(self.project, "git", "commit", "-qm", "chore: adopt agentic harness")
        agent = self.work / "fake-agent.sh"
        agent.write_text("#!/bin/sh\n"
                         "cat > \"$PROMPT_OUT\"\n"
                         "sed -i.bak 's/^- \\[ \\] \\*\\*Task 6.1/- [x] **Task 6.1/' backbone/3-TASKS.md\n"
                         "rm -f backbone/3-TASKS.md.bak\n"
                         "echo done > out-6.1.txt\n"
                         "git add -A && HARNESS_VERIFY=off git commit -qm 'feat: task 6.1'\n"
                         "echo '{\"type\":\"result\",\"total_cost_usd\":0.1,\"num_turns\":1,\"result\":\"ok\"}'\n")
        agent.chmod(0o755)
        prompt = self.work / "prompt.txt"
        env = dict(self.env, HARNESS_AUTONOMY="autonomous", HARNESS_TEST_CMD="true", HARNESS_VERIFY="block",
                   HARNESS_DELIVER="off", HARNESS_AGENT_CMD=shlex.quote(str(agent)), PROMPT_OUT=str(prompt))
        result = subprocess.run(["python3", "-B", str(self.launcher), "run", "--worktree", "--only", "6.1"],
                                cwd=self.project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r"run: done\s+task 6.1")
        self.assertEqual(self.run_at(self.project, "git", "log", "-1", "--format=%s", "harness/task-6.1").stdout.strip(),
                         "feat: task 6.1")
        self.assertIn("payload/owned/scripts/harness/lib/harness.py", prompt.read_text())
        self.assertNotIn("python3 scripts/harness/lib/harness.py", prompt.read_text())

    def test_orca_drives_tasks_with_the_pinned_engine(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        tasks = self.project / "backbone/3-TASKS.md"
        tasks.write_text(tasks.read_text() + "- [ ] **Task 6.1: Item** (spec: backbone/specs/6.1.md)\n")
        self.run_at(self.project, "git", "add", "-A")
        self.run_at(self.project, "git", "commit", "-qm", "chore: adopt agentic harness")
        orca = self.work / "fake-orca.py"
        shutil.copy2(ROOT / "tests/fake-orca.py", orca)
        state = self.work / "orca-state.json"
        env = dict(self.env, HARNESS_AUTONOMY="autonomous", HARNESS_TEST_CMD="true", HARNESS_VERIFY="block",
                   HARNESS_ORCA_BIN=str(orca), HARNESS_ORCA_LAUNCH_WAIT="0", FAKE_ORCA_STATE=str(state),
                   FAKE_ORCA_WT=str(self.work / "orca-worktrees"))
        result = subprocess.run(["python3", "-B", str(self.launcher), "orca", "--tasks", "6.1", "--wait-ms", "10"],
                                cwd=self.project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        specs = json.loads(state.read_text()).get("specs") if state.exists() else None
        self.assertTrue(specs, result.stdout + result.stderr)
        self.assertIn("Harness step for task 6.1", specs[0])
        self.assertIn("payload/owned/scripts/harness/lib/harness.py", specs[0])
        self.assertNotIn("python3 scripts/harness/lib/harness.py", specs[0])

    def test_commits_in_a_linked_worktree_run_the_pinned_engine(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        self.run_at(self.project, "git", "add", "-A")
        self.run_at(self.project, "git", "commit", "-qm", "chore: adopt agentic harness")
        tree = self.work / "tree"
        self.run_at(self.project, "git", "worktree", "add", "-q", "-b", "feature", str(tree), "HEAD")
        (tree / "notes.txt").write_text("notes\n")
        self.run_at(tree, "git", "add", "-A")
        commit = self.run_at(tree, "git", "commit", "-qm", "docs: notes", check=False)
        self.assertEqual(commit.returncode, 0, commit.stdout + commit.stderr)
        tasks = tree / "backbone/3-TASKS.md"
        tasks.write_text(tasks.read_text() + "- [x] **Task 7.1: Unjudged** (spec: backbone/specs/7.1.md)\n")
        self.run_at(tree, "git", "add", "-A")
        env = dict(self.env, HARNESS_VERIFY="block")
        refused = subprocess.run(["git", "commit", "-qm", "feat: task 7.1"], cwd=tree, env=env,
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertNotEqual(refused.returncode, 0, refused.stdout + refused.stderr)
        self.assertIn("7.1", refused.stdout + refused.stderr)

    def test_pin_brings_the_release_files_to_the_new_release(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        shim = self.source / "plugin/pre-commit"
        shim.write_text(shim.read_text() + "# 0.30.2\n")
        workflow = self.source / "payload/owned/.github/workflows/harness-verify.yml"
        workflow.write_text(workflow.read_text() + "# 0.30.2\n")
        self.set_release_version("0.30.2")
        self.run_at(self.source, "git", "add", "-A")
        self.run_at(self.source, "git", "commit", "-qm", "release 0.30.2")
        self.run_at(self.source, "git", "tag", "v0.30.2")
        result = self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.2")
        self.assertEqual((self.project / ".githooks/pre-commit").read_text(), shim.read_text())
        self.assertTrue((self.project / ".githooks/pre-commit").stat().st_mode & 0o111)
        self.assertEqual((self.project / ".github/workflows/harness-verify.yml").read_text(), workflow.read_text())
        self.assertIn(".githooks/pre-commit", result.stdout)


    def release_sandbox(self, version, changed=()):
        """Release v<version> with each named sandbox file changed; returns the release's sandbox folder."""
        folder = self.source / "payload/owned" / SANDBOX
        for name in changed:
            path = folder / name
            path.write_text(path.read_text() + "# %s\n" % version)
        self.set_release_version(version)
        self.run_at(self.source, "git", "add", "-A")
        self.run_at(self.source, "git", "commit", "-qm", "release " + version)
        self.run_at(self.source, "git", "tag", "v" + version)
        return folder

    def edit_allowlist(self):
        """The project's docker-compose.yml with an extra allowlisted host, as a user sets it."""
        compose = self.project / SANDBOX / "docker-compose.yml"
        compose.write_text(compose.read_text().replace('HARNESS_FIREWALL_ALLOW: ""', 'HARNESS_FIREWALL_ALLOW: "pypi.org"'))
        return compose

    def test_init_installs_the_sandbox_of_the_pinned_release(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")

        release = self.work / "cache/0.30.0/payload/owned" / SANDBOX
        kept = json.loads((self.project / "backbone/.harness-lock.json").read_text())["kept"]
        for source in sorted(release.iterdir()):
            installed = self.project / SANDBOX / source.name
            with self.subTest(name=source.name):
                self.assertEqual(installed.read_bytes(), source.read_bytes())
                self.assertEqual(os.access(str(installed), os.X_OK), os.access(str(source), os.X_OK))
                self.assertEqual(kept["%s/%s" % (SANDBOX, source.name)], sha256(source))
        self.assertTrue((self.project / SANDBOX / "thin-engine.py").is_file())

    def test_pin_updates_the_sandbox_files_nobody_edited_and_keeps_an_edited_one(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        compose = self.edit_allowlist()
        release = self.release_sandbox("0.30.2", changed=("Dockerfile", "docker-compose.yml"))

        result = self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.2", check=False)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual((self.project / SANDBOX / "Dockerfile").read_bytes(), (release / "Dockerfile").read_bytes())
        self.assertIn('HARNESS_FIREWALL_ALLOW: "pypi.org"', compose.read_text())
        self.assertEqual((self.project / SANDBOX / "docker-compose.yml.harness-new").read_bytes(),
                         (release / "docker-compose.yml").read_bytes())
        self.assertIn("CONFLICT", result.stdout)
        self.assertIn("docker-compose.yml.harness-new", result.stdout)
        self.assertEqual(json.loads((self.project / "backbone/.harness-lock.json").read_text())["version"], "0.30.2")

    def test_pin_keeps_an_edited_sandbox_file_the_release_did_not_change(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        compose = self.edit_allowlist()

        result = self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.1")

        self.assertIn('HARNESS_FIREWALL_ALLOW: "pypi.org"', compose.read_text())
        self.assertFalse((self.project / SANDBOX / "docker-compose.yml.harness-new").exists())
        self.assertNotIn("CONFLICT", result.stdout)

    def test_pin_adds_the_sandbox_to_a_project_pinned_before_thin_mode_had_it(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        shutil.rmtree(str(self.project / ".devcontainer"))
        lock_path = self.project / "backbone/.harness-lock.json"
        lock = json.loads(lock_path.read_text())
        lock["kept"] = {name: digest for name, digest in lock["kept"].items() if not name.startswith(SANDBOX)}
        lock_path.write_text(json.dumps(lock, indent=2) + "\n")

        self.run_at(self.project, "python3", "-B", str(self.launcher), "pin", "0.30.1")

        self.assertTrue((self.project / SANDBOX / "docker-compose.yml").is_file())
        self.assertIn(SANDBOX + "/docker-compose.yml", json.loads(lock_path.read_text())["kept"])

    def test_doctor_in_the_sandbox_needs_claude_code_to_load_the_pinned_plugin(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        image = dict(self.env, HARNESS_SANDBOX_IMAGE="node@sha256:" + "a" * 64)
        image.pop("CLAUDE_CODE_PLUGIN_DIRS", None)
        pinned, other, empty = self.work / "plugins", self.work / "other-plugins", self.work / "no-plugins"
        for folder in (pinned, other, empty):
            folder.mkdir()
        (pinned / "agentic-harness").symlink_to(self.work / "cache/0.30.0")
        (other / "agentic-harness").symlink_to(self.source)

        def doctor(plugin_dirs=None, inside=True):
            env = dict(image if inside else self.env)
            if plugin_dirs is not None:
                env["CLAUDE_CODE_PLUGIN_DIRS"] = plugin_dirs
            result = self.run_at(self.project, "python3", "-B", str(self.launcher), "doctor", env=env, check=False)
            return result.stdout + result.stderr

        missing = "Claude Code sessions in this sandbox would not load the agentic-harness plugin v0.30.0"
        self.assertIn(missing, doctor())
        self.assertIn("thin-engine.py", doctor())
        self.assertNotIn(missing, doctor(str(pinned)))
        self.assertNotIn(missing, doctor("%s:%s" % (empty, self.work / "cache/0.30.0")))
        self.assertIn("v0.30.1", doctor(str(other)))
        self.assertIn(missing, doctor("%s:%s" % (other, pinned)))
        self.assertNotIn(missing, doctor(inside=False))
        unreadable = self.work / "unreadable-plugins"
        unreadable.mkdir(mode=0)
        self.addCleanup(unreadable.chmod, 0o755)
        self.assertNotIn(missing, doctor("%s:%s" % (unreadable, pinned)))
        self.assertNotIn("Traceback", doctor("%s:%s" % (unreadable, pinned)))

    def test_run_trusts_the_pinned_releases_own_sandbox_its_allowed_edits_and_an_approved_one(self):
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        stubs = self.work / "stubs"
        stubs.mkdir()
        for name in ("devcontainer", "docker"):
            (stubs / name).write_text("#!/bin/sh\nexit 0\n")
            (stubs / name).chmod(0o755)
        env = dict(self.env, HARNESS_SANDBOX_START="on", PATH="%s:%s" % (stubs, self.env["PATH"]),
                   HOME=str(self.work / "home"))

        def doctor():
            return self.run_at(self.project, "python3", "-B", str(self.launcher), "doctor", env=env, check=False).stdout

        as_released = doctor()
        self.edit_allowlist()
        allowlisted = doctor()
        dockerfile = self.project / SANDBOX / "Dockerfile"
        dockerfile.write_text(dockerfile.read_text() + "RUN true\n")
        edited = doctor()
        self.run_at(self.project, "python3", "-B", str(self.launcher), "sandbox-approve", env=env)
        approved = doctor()

        self.assertNotIn("sandbox-approve", as_released)
        self.assertNotIn("sandbox-approve", allowlisted)
        self.assertIn("sandbox-approve", edited)
        self.assertNotIn("sandbox-approve", approved)

    def test_only_the_shipped_definition_with_its_allowed_differences_counts_as_a_container(self):
        """The release's own definition, byte for byte, with only the allowlist, resource limits, the base image's tag
        or digest and a workspace subfolder changed, is the sandbox a judge pass may call a container; anything else
        is custom, which runs once approved but records isolation_class custom."""
        self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
        folder = self.project / SANDBOX
        compose, config, dockerfile = (folder / "docker-compose.yml", folder / "devcontainer.json",
                                       folder / "Dockerfile")
        agent, egress = "  agent:\n    build: .\n", "  egress:\n    build: .\n"
        image = "ARG HARNESS_SANDBOX_IMAGE=node:22-bookworm@sha256:"
        cases = (   # (file, old, new, the class sandbox-approve names)
            (compose, None, None, "shipped"),
            (compose, 'HARNESS_FIREWALL_ALLOW: ""', 'HARNESS_FIREWALL_ALLOW: "pypi.org repo.maven.apache.org"', "shipped"),
            (dockerfile, image, "ARG HARNESS_SANDBOX_IMAGE=node:22-bookworm-slim@sha256:", "shipped"),
            (dockerfile, "\nFROM", " \nFROM", "custom"),
            (dockerfile, image, "ARG HARNESS_SANDBOX_IMAGE=docker.io/library/node:22-bookworm@sha256:", "custom"),
            (dockerfile, image, "ARG HARNESS_SANDBOX_IMAGE=ghcr.io/someone/node:22-bookworm@sha256:", "custom"),
            (dockerfile, image, "ARG HARNESS_SANDBOX_IMAGE=node-evil:22-bookworm@sha256:", "custom"),
            (config, '"workspaceFolder": "/workspace"', '"workspaceFolder": "/workspace/app"', "shipped"),
            (config, '"workspaceFolder": "/workspace"', '"workspaceFolder": "/workspace/../etc"', "custom"),
            (compose, agent, agent + "    mem_limit: 4g\n    cpus: 2\n    pids_limit: 512\n", "shipped"),
            (compose, egress, egress + '    mem_limit: "512m"\n', "shipped"),
            (compose, agent, agent + "    mem_limit: 4g # and more\n", "custom"),
            (compose, agent, agent + "    cpus: 2\n    cpus: 2\n", "custom"),
            (compose, "    cap_drop: [NET_ADMIN, NET_RAW]\n", "    cap_drop: [NET_ADMIN, NET_RAW]\n    cpus: 2\n",
             "custom"),
            # The agent command decides what runs in the container, the harness's hooks included.
            (compose, "HARNESS_AGENT_CMD: claude -p --dangerously-skip-permissions --output-format json",
             "HARNESS_AGENT_CMD: codex exec --dangerously-bypass-hook-trust", "custom"),
            # Docker splits a Dockerfile only on \n: with a form feed, the COPY is part of the comment above it.
            (dockerfile, "\nCOPY managed-settings.json", "\fCOPY managed-settings.json", "custom"),
            (dockerfile, "USER agent\n", "USER agent\r\n", "custom"),
            (compose, 'HARNESS_FIREWALL_ALLOW: ""', 'HARNESS_FIREWALL_ALLOW: ""\r    privileged: true', "custom"),
            (compose, 'HARNESS_FIREWALL_ALLOW: ""', "HARNESS_FIREWALL_ALLOW: ~", "custom"),
            (config, '"name": "harness-agent"', '"name":  "harness-agent"', "custom"),
            (compose, agent, agent + "    privileged: true\n", "custom"),
            (compose, agent, agent + "    env_file: [/etc/hosts]\n", "custom"),
            (compose, "      - ../..:/workspace:cached\n",
             "      - ../..:/workspace:cached\n      - /var/run:/host-run\n", "custom"),
            (compose, "    network_mode: service:egress\n", "    network_mode: container:other\n", "custom"),
            (compose, '    security_opt: ["no-new-privileges:true"]',
             '    security_opt: ["no-new-privileges:true", "seccomp=unconfined.json"]', "custom"),
            (config, '"name"', '"features": {"ghcr.io/devcontainers/features/docker-in-docker:2": {}}, "name"', "custom"),
            (config, '"name"', '"appPort": [8080], "name"', "custom"),
            (config, '"workspaceFolder": "/workspace"', '"workspaceFolder": "/elsewhere"', "custom"),
            (dockerfile, "USER agent\n", "USER agent\nRUN true\n", "custom"),
            (folder / "egress.py", "LOG = ", "LOG = LOG_PATH = ", "custom"),
        )
        for path, old, new, expected in cases:
            kept = path.read_bytes()
            with self.subTest(file=path.name, change=new):
                if old is not None:
                    self.assertIn(old.encode(), kept)
                    path.write_bytes(kept.replace(old.encode(), new.encode(), 1))
                approved = self.run_at(self.project, "python3", "-B", str(self.launcher), "sandbox-approve",
                                       env=dict(self.env, HOME=str(self.work / "home")))

                self.assertIn("definition: %s" % expected, approved.stdout)
            path.write_bytes(kept)
        extra = folder / "notes.txt"
        extra.write_text("an extra file\n")
        approved = self.run_at(self.project, "python3", "-B", str(self.launcher), "sandbox-approve",
                               env=dict(self.env, HOME=str(self.work / "home")))
        self.assertIn("definition: custom", approved.stdout)
        self.assertIn("notes.txt", approved.stdout)

    if given is not None:
        @settings(max_examples=examples(80), deadline=None)
        @given(data=st.data(), name=st.sampled_from(sorted(p.name for p in (ROOT / "payload/owned" / SANDBOX).iterdir())),
               change=st.sampled_from(("replace", "insert", "delete")))
        def test_any_byte_changed_outside_the_allowed_values_makes_the_definition_custom(self, data, name, change):
            if not (self.project / SANDBOX).is_dir():
                self.run_at(self.project, "python3", "-B", str(self.launcher), "init", "--thin")
            path = self.project / SANDBOX / name
            shipped = path.read_bytes()
            prefix = ALLOWED_VALUE_AFTER.get(name)
            start = shipped.index(prefix) + len(prefix) if prefix else len(shipped) + 1
            end = shipped.index(b"\n", start) if prefix else start
            last = len(shipped) if change == "insert" else len(shipped) - 1
            at = data.draw(st.integers(0, last).filter(lambda i: not start <= i <= end if change == "insert"
                                                       else not start <= i < end), label="at")
            byte = bytes([data.draw(st.integers(0, 255).filter(lambda b: change != "replace" or b != shipped[at]),
                                    label="byte")])
            changed = {"replace": shipped[:at] + byte + shipped[at + 1:], "insert": shipped[:at] + byte + shipped[at:],
                       "delete": shipped[:at] + shipped[at + 1:]}[change]
            path.write_bytes(changed)
            try:
                approved = self.run_at(self.project, "python3", "-B", str(self.launcher), "sandbox-approve",
                                       env=dict(self.env, HOME=str(self.work / "home")), check=False)
            finally:
                path.write_bytes(shipped)

            self.assertIn("definition: custom", approved.stdout, approved.stdout + approved.stderr)


class ThinHookDocs(unittest.TestCase):
    def test_the_docs_promise_a_local_pre_push_check_only_for_full_installs(self):
        """A thin install ships only the pre-commit shim (ADR-001) and thin agents read these docs,
        so any pre-push check they mention must be marked as a full install's."""
        for name in ("payload/owned/AGENTS.md", "payload/owned/backbone/HOOKS.md",
                     "payload/owned/.claude/agents/deliverer.md", "payload/owned/.codex/agents/deliverer.toml",
                     "payload/owned/.opencode/agents/deliverer.md"):
            lines = enumerate((ROOT / name).read_text().splitlines(), 1)
            for number, line in [(number, line) for number, line in lines if "pre-push" in line.lower()]:
                with self.subTest(file=name, line=number):
                    self.assertIn("full install", line.lower(), line)


if __name__ == "__main__":
    unittest.main()
