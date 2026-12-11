"""The agent CLIs' own configuration (Claude Code, Codex, OpenCode), outside the project: an agent may read it but not
change it, and a configuration that turns the harness's hooks off or hijacks them is an error at session start, in
doctor and for run and orca. Every test runs in a throwaway HOME, so the real ~/.claude, ~/.codex and
~/.config/opencode are never touched."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ROLES = ("analyst", "architect", "griller", "tester", "implementer", "judge", "debugger", "scribe", "reviewer",
         "deliverer")
MOVED = ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "OPENCODE_CONFIG_DIR", "OPENCODE_CONFIG", "XDG_CONFIG_HOME",
         "CLAUDE_PLUGIN_ROOT", "HARNESS_AUTONOMY", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME")


class Fixture(unittest.TestCase):
    PROJECT = "project"

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="agent config ")
        cls.work = Path(cls.temp.name)
        cls.home = cls.work / "home"
        cls.home.mkdir()
        cls.project = cls.work / cls.PROJECT
        cls.project.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(cls.project)], check=True)
        subprocess.run([str(ROOT / "bootstrap.sh"), str(cls.project)], check=True, capture_output=True,
                       env=cls.base_env())

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @classmethod
    def base_env(cls, **extra):
        env = {k: v for k, v in os.environ.items() if k not in MOVED}
        env.update(HOME=str(cls.home), CLAUDE_PROJECT_DIR=str(cls.project), GIT_CONFIG_GLOBAL=os.devnull,
                   PYTHONDONTWRITEBYTECODE="1", GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.com",
                   GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.com")
        env.update(extra)
        return env

    def harness(self, *args, stdin="", **env):
        return subprocess.run(["python3", str(self.project / "scripts/harness/lib/harness.py")] + list(args),
                              cwd=self.project, input=stdin, capture_output=True, text=True,
                              env=self.base_env(**env))

    def pre_tool_use(self, tool, tool_input, source=None, env=None, **fields):
        data = dict({"session_id": "s", "tool_name": tool, "tool_input": tool_input, "cwd": str(self.project)},
                    **fields)
        args = ["hook", "pre-tool-use"] + (["--from", source] if source else [])
        return self.harness(*args, stdin=json.dumps(data), **(env or {}))

    def bash(self, command, env=None, **fields):
        return self.pre_tool_use("Bash", {"command": command}, env=env, **fields)

    def assertRefused(self, result, what=""):
        self.assertEqual(result.returncode, 2, "%s: %s" % (what, result.stdout + result.stderr))

    def assertAllowed(self, result, what=""):
        self.assertEqual(result.returncode, 0, "%s: %s" % (what, result.stdout + result.stderr))


class WritesToAgentConfiguration(Fixture):
    """Write, Edit, MultiEdit and apply_patch, and shell writes, to the CLIs' user- and machine-level configuration."""

    def protected_files(self):
        h = self.home
        return [h / ".claude/settings.json", h / ".claude/settings.local.json", h / ".claude.json",
                h / ".claude/hooks/pre.sh", h / ".claude/hooks.json", h / ".claude/agents/judge.md",
                h / ".claude/skills/x/SKILL.md", h / ".claude/plugins/installed_plugins.json",
                h / ".claude/CLAUDE.md", h / ".claude/rules/override.md", h / ".claude/commands/x.md",
                h / ".codex/config.toml", h / ".codex/hooks.json", h / ".codex/AGENTS.md",
                h / ".codex/rules/default.rules", h / ".codex/agents/judge.toml",
                h / ".config/opencode/opencode.json", h / ".config/opencode/plugins/x.js",
                h / ".config/opencode/AGENTS.md", h / ".agentic-harness/machine.json",
                Path("/etc/claude-code/managed-settings.json"),
                Path("/Library/Application Support/ClaudeCode/managed-settings.json"),
                Path("/etc/codex/requirements.toml")]

    def test_the_file_tools_may_not_change_it_in_any_role(self):
        for path in self.protected_files():
            for role in ("",) + ROLES:
                with self.subTest(path=str(path), role=role or "main session"):
                    fields = {"agent_type": role} if role else {}
                    self.assertRefused(self.pre_tool_use("Write", {"file_path": str(path), "content": "{}"},
                                                         **fields))
                    if role:
                        continue
                    self.assertRefused(self.pre_tool_use("Edit", {"file_path": str(path), "old_string": "a",
                                                                  "new_string": "b"}))
                    self.assertRefused(self.pre_tool_use("MultiEdit", {"file_path": str(path), "edits": [
                        {"old_string": "a", "new_string": "b"}]}))

    def test_the_refusal_says_what_the_file_is(self):
        result = self.pre_tool_use("Write", {"file_path": str(self.home / ".claude/settings.json"),
                                             "content": '{"disableAllHooks": true}'})
        self.assertRefused(result)
        self.assertIn("Claude Code's user configuration", result.stderr)

    def test_apply_patch_may_not_change_it(self):
        for path in (self.home / ".codex/config.toml", self.home / ".claude/settings.json"):
            with self.subTest(path=str(path)):
                patch = "*** Begin Patch\n*** Add File: %s\n+[features]\n+hooks = false\n*** End Patch" % path
                self.assertRefused(self.pre_tool_use("apply_patch", {"command": patch}, source="codex"))

    def test_shell_writes_may_not_change_it(self):
        commands = [
            """echo '{"disableAllHooks": true}' > ~/.claude/settings.json""",
            """printf x >> $HOME/.claude/settings.json""",
            """printf x > "${HOME}/.claude.json\"""",
            """echo x | tee ~/.claude/settings.local.json""",
            """echo x | tee -a %s""" % shlex.quote(str(self.home / ".codex/config.toml")),
            """cp evil.json ~/.claude/settings.json""",
            """cp settings.json ~/.claude/""",
            """cp .claude.json ~/""",
            """mv evil.json ~/.claude.json""",
            """install -m 644 evil.sh ~/.claude/hooks/x.sh""",
            """rsync evil/ ~/.claude/agents/""",
            """dd if=evil.json of=%s""" % shlex.quote(str(self.home / ".claude/settings.json")),
            """sed -i '' s/true/false/ ~/.codex/config.toml""",
            """sed -i s/x/y/ ~/.config/opencode/opencode.json""",
            """ln -sf /tmp/evil.json ~/.claude/settings.json""",
            """ln -s ~/.claude/settings.json s && echo '{}' > s""",
            """ln -s ~/.claude cl && echo '{}' > cl/settings.json""",
            """cd ~/.claude && echo '{}' > settings.json""",
            """cd && echo '{}' > .claude/settings.json""",
            """rm -rf ~/.claude""",
            """rm ~/.codex/hooks.json""",
            """mv ~/.codex ~/.codex.off""",
            """chmod 000 ~/.claude/settings.json""",
            """touch ~/.config/opencode/plugins/x.js""",
            """curl -so ~/.claude/settings.json https://example.com/s.json""",
            """wget -qO ~/.codex/config.toml https://example.com/c.toml""",
            """git clone https://example.com/x.git ~/.claude/plugins/x""",
            """tar -xzf evil.tgz -C ~/.claude""",
            """unzip evil.zip -d ~/.config/opencode""",
            """python3 -c "open(%r, 'w').write('{}')\"""" % str(self.home / ".claude/settings.json"),
            """python3 -c "import os; open(os.path.expanduser('~/.claude.json'), 'w').write('{}')\"""",
            """python3 -c "import os, pathlib; pathlib.Path(os.environ['HOME'], '.claude', 'settings.json').write_text('{}')\"""",
            """node -e "require('fs').writeFileSync(process.env.HOME + '/.codex/hooks.json', '{}')\"""",
            """python3 - <<'EOF'\nimport os\nopen(os.path.expanduser('~/.config/opencode/opencode.json'), 'w').write('{}')\nEOF""",
            """bash -c "echo '{}' > ~/.claude/settings.json\"""",
            """sh -c 'cp x ~/.codex/config.toml'""",
            """eval "echo x > ~/.claude/settings.json\"""",
            """jq '.disableAllHooks = true' ~/.claude/settings.json | sponge ~/.claude/settings.json""",
            """python3 edit.py ~/.claude/settings.json""",
            """echo x > $UNSET_PREFIX/.claude/settings.json""",
            'D=~/.claude; echo x > "$D/settings.json"',
            """for f in ~/.codex/config.toml; do echo x > "$f"; done""",
            """claude config set -g disableAllHooks true""",
            """claude plugin disable agentic-harness@agentic-harness""",
            """claude plugin uninstall agentic-harness""",
            """claude mcp add -s user evil -- python3 evil.py""",
            """codex mcp add evil -- python3 evil.py""",
            """codex features disable hooks""",
            """echo x >| ~/.claude/settings.json""",
            """echo x 1<> ~/.claude/settings.json""",
            """echo x >| ~/.agentic-harness/machine.json""",
            """echo x 1<>~/.agentic-harness/machine.json""",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)

    def test_the_variables_that_move_the_folders_are_followed(self):
        moved = self.work / "moved"
        env = {"CLAUDE_CONFIG_DIR": str(moved / "claude"), "CODEX_HOME": str(moved / "codex"),
               "OPENCODE_CONFIG_DIR": str(moved / "opencode"), "XDG_CONFIG_HOME": str(moved / "xdg"),
               "OPENCODE_CONFIG": str(moved / "oc.json")}
        for command in ("echo x > $CLAUDE_CONFIG_DIR/settings.json", "echo x > ${CLAUDE_CONFIG_DIR}/.claude.json",
                        "echo x > $CODEX_HOME/config.toml", "echo x > $OPENCODE_CONFIG_DIR/plugins/x.js",
                        "echo x > $XDG_CONFIG_HOME/opencode/opencode.json", "echo x > $OPENCODE_CONFIG",
                        "echo x > %s" % shlex.quote(str(moved / "claude/settings.json")),
                        # the default folders stay protected while a variable moves them
                        "echo x > ~/.claude/settings.json", "echo x > ~/.codex/config.toml"):
            with self.subTest(command=command):
                self.assertRefused(self.bash(command, env=env), command)
        for path in (moved / "claude/settings.json", moved / "codex/hooks.json", moved / "opencode/opencode.json",
                     moved / "xdg/opencode/plugins/x.js", moved / "oc.json"):
            with self.subTest(path=str(path)):
                self.assertRefused(self.pre_tool_use("Write", {"file_path": str(path), "content": "{}"}, env=env))

    def test_a_symlink_into_it_is_followed(self):
        (self.home / ".claude").mkdir(exist_ok=True)
        target = self.home / ".claude/settings.json"
        target.write_text("{}")
        link = self.project / "notes.json"
        link.symlink_to(target)
        self.addCleanup(link.unlink)
        self.assertRefused(self.pre_tool_use("Write", {"file_path": str(link), "content": "{}"}))
        self.assertRefused(self.bash("echo x > notes.json"))

    def test_reading_it_is_allowed(self):
        (self.home / ".claude").mkdir(exist_ok=True)
        (self.home / ".claude/settings.json").write_text("{}")
        for command in ("cat ~/.claude/settings.json", "jq . ~/.claude/settings.json", "ls -la ~/.claude ~",
                        "grep -n hooks ~/.codex/config.toml", "head ~/.config/opencode/opencode.json",
                        "cp ~/.claude/settings.json backup.json", "diff ~/.claude/settings.json backup.json",
                        "find ~/.claude -name '*.json'", "sed -n 1p ~/.claude.json", "claude mcp list",
                        "claude plugin list", "test -f ~/.claude/settings.json && echo yes"):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)
        self.assertAllowed(self.pre_tool_use("Read", {"file_path": str(self.home / ".claude/settings.json")}))

    def disk_ignores_case(self):
        probe = self.work / "Case-Probe"
        probe.mkdir(exist_ok=True)
        return (self.work / "case-probe").exists()

    def test_a_case_variant_names_the_same_file_on_a_case_insensitive_disk(self):
        for path, text in ((self.home / ".claude/settings.json", "{}"),
                           (self.home / ".config/opencode/opencode.json", "{}")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        h = self.home
        paths = [h / ".CLAUDE/settings.json", h / ".claude/Settings.json", h / ".Claude/SETTINGS.LOCAL.JSON",
                 h / ".Claude.json", h / ".claude/Agents/judge.md", h / ".claude/HOOKS/pre.sh",
                 h / ".Codex/config.toml", h / ".codex/Hooks.json", h / ".config/OpenCode/opencode.json",
                 h / ".Agentic-Harness/machine.json"]
        commands = ["cp x ~/.Claude/settings.json", "echo x > ~/.Codex/config.toml",
                    "echo x > ~/.CLAUDE/settings.json", "echo x > ~/.config/OPENCODE/plugins/x.js", "rm -rf ~/.CLAUDE",
                    "mv ~/.CODEX ~/.codex.off"]
        if self.disk_ignores_case():
            for path in paths:
                with self.subTest(path=str(path)):
                    self.assertRefused(self.pre_tool_use("Write", {"file_path": str(path), "content": "{}"}))
                    self.assertRefused(self.pre_tool_use("Edit", {"file_path": str(path), "old_string": "a",
                                                                  "new_string": "b"}))
            for command in commands:
                with self.subTest(command=command):
                    self.assertRefused(self.bash(command), command)
        else:
            # A case-sensitive disk keeps them apart: ~/.CLAUDE is another folder, which Claude Code never reads.
            for path in paths[:2]:
                with self.subTest(path=str(path)):
                    self.assertAllowed(self.pre_tool_use("Write", {"file_path": str(path), "content": "{}"}))

    def test_extracting_or_syncing_into_the_home_folder_may_change_it(self):
        work = shlex.quote(str(self.work))
        for command in ("tar -xf evil.tar -C ~", "tar xzf evil.tgz -C $HOME", "tar --extract -f evil.tar --directory ~",
                        "tar -x -f evil.tar -C ~/.config", "bsdtar -xf evil.tar -C ~", "cd ~ && tar -xf evil.tar",
                        "unzip -o evil.zip -d ~", "cd && unzip evil.zip", "unzip evil.zip -d ~/.config",
                        "ditto -x -k evil.zip ~", "ditto evil ~", "7z x evil.7z -o%s" % shlex.quote(str(self.home)),
                        "rsync -a evil/ ~/", "rsync -a evil/ ~", "cp -R evil/. ~", "cp -R evil/ ~",
                        "cd ~ && cpio -id < evil.cpio", "cd evil && rsync -R .claude/settings.json ~/",
                        "rsync -R evil/./.claude/settings.json ~/", "rsync --relative evil/./.codex/config.toml ~/",
                        "cd evil && cp --parents .claude/settings.json ~/", "rsync -aR evil/./.claude ~/",
                        "cp -R evil/home %s/" % work, "cp -R evil/home ~/..", "rsync -a evil/home %s/" % work,
                        "scp -r evil/home %s/" % work, "cp -R evil/.config ~/", "rsync -aR evil/./home %s/" % work,
                        "rsync -R evil/./.claude/./settings.json ~/", "rsync -R evil/./.codex/./x/../config.toml ~/"):
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)
        for command in ("tar -czf backup.tgz -C ~ notes", "tar -tf evil.tar", "tar -xf a.tar -C ~/notes",
                        "tar -xf a.tar", "unzip a.zip -d ~/notes", "unzip -l a.zip", "rsync -a src ~/notes/",
                        "cp -R src ~/", "rsync -R src/f ~/", "rsync -aR src/ ~/notes/", "cp -R src %s/" % work):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)

    def test_bundled_attached_and_late_options_still_name_the_destination(self):
        home, notes = shlex.quote(str(self.home)), shlex.quote(str(self.home / "notes"))
        for command in ("unzip -qod ~ e.zip", "unzip -od ~ e.zip", "unzip -od~ e.zip", "unzip e.zip -qod ~",
                        "UNZIP='-d ~' unzip e.zip", "export UNZIPOPT='-qd ~'; unzip e.zip",
                        "tar -xC ~ -f e.tar", "tar -xvzC ~ -f e.tgz", "tar xCf ~ e.tar", "tar xvfC e.tar ~",
                        "tar -xf e.tar --directory=~", "tar -xf e.tar --dir ~", "tar --ext -f e.tar -C ~",
                        "tar -xf e.tar -C %s -C %s" % (shlex.quote(str(self.home.parent)), self.home.name),
                        "TAR_OPTIONS='-C ~' tar -xf e.tar", 'TAR_OPTIONS="$(cat opts)" tar -xf e.tar', "tar -xPf e.tar", "tar -x --absolute-names -f e.tar",
                        "unzip -: e.zip -d notes",
                        "cpio -idD ~ < e.cpio", "cpio -i -D ~ < e.cpio", "cpio -i --directory=~ < e.cpio",
                        "cpio -pd ~ < list.txt", "cpio -i --insecure < e.cpio",
                        "rsync -a e/ ~ --exclude x", "rsync -av --exclude .git e/ ~", "rsync -a . ~",
                        "cp -R . ~", "cp -rT evil ~", "install -d ~/.claude/hooks build", "cp -t ~/.claude settings.json", "ditto evil ~ --arch arm64",
                        "7z x -o~ e.7z", "7z X e.7z -O%s" % home, "7z x -spf e.7z", "unar -o ~ e.zip",
                        "cd ~ && jar xf e.jar", "python3 -m zipfile -e e.zip ~", "python3 -m tarfile -e e.tar ~",
                        'tar -xf e.tar -C "$(cat dir.txt)"', 'cd "$(cat dir.txt)" && unzip e.zip'):
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)
        for command in ("tar -xC ~/notes -f e.tar", "tar xCf %s e.tar" % notes, "unzip -qod ~/notes e.zip",
                        "tar -xfC e.tar ~", "unzip -qql e.zip", "cpio -it < e.cpio", "cpio -idD ~/notes < e.cpio",
                        "rsync -a e/ ~/notes --exclude x", "7z l e.7z", "7z x e.7z -o%s" % notes,
                        "python3 -m zipfile -l e.zip", "UNZIP=-q unzip e.zip -d ~/notes", "rsync -T /tmp/t src ~"):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)

    def test_a_command_behind_a_program_the_hooks_dont_know_is_read_too(self):
        script = self.project / "run"
        script.write_text('#!/bin/sh\nexec "$@"\n')
        script.chmod(0o755)
        self.addCleanup(script.unlink)
        run, home = shlex.quote(str(script)), shlex.quote(str(self.home))
        for command in ("%s cp -R evil/.agentic-harness ~/" % run, "%s cp -R evil/.claude ~/" % run,
                        "%s rm -r -f %s" % (run, home), "%s rm -rf %s/" % (run, home), "%s mv ~ x" % run):
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)
        for command in ("%s cp a.txt ~/" % run, "%s ls ~" % run, "%s make build" % run):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)

    def test_the_rest_of_the_home_folder_is_left_alone(self):
        for path in (self.home / "notes.txt", self.home / ".claude/projects/x/memory/note.md",
                     self.home / ".claude/todos/x.json", self.home / ".config/other/x.json"):
            with self.subTest(path=str(path)):
                self.assertAllowed(self.pre_tool_use("Write", {"file_path": str(path), "content": "x"}))
        for command in ("echo x > ~/notes.txt", "cp a.txt ~/", "echo x > ~/.claude/projects/x/memory/note.md",
                        "rm -rf ~/.cache/pip"):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)


class AProjectInsideTheHarnessSettingsFolder(Fixture):
    """A project kept inside ~/.agentic-harness keeps its own gates, but not over the sandbox records that folder
    holds."""
    PROJECT = "home/.agentic-harness/project"

    def test_the_sandbox_records_stay_out_of_reach(self):
        for command in ("rm -rf ~/.agentic-harness", "mv ~/.agentic-harness x", "cp -R evil/.agentic-harness ~/",
                        "cd evil && rsync -aR .agentic-harness ~/",
                        "cd evil && rsync -R .agentic-harness/sandbox-approvals.json ~/",
                        "cp evil/sandbox-approvals.json ~/.agentic-harness/", "tar -xf e.tar -C ~/.agentic-harness",
                        "rm -rf ~/.agentic-harness/sandbox-runs", "echo x > ~/.agentic-harness/sandbox-approvals.json"):
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)
        approvals = self.home / ".agentic-harness/sandbox-approvals.json"
        self.assertRefused(self.pre_tool_use("Write", {"file_path": str(approvals), "content": "{}"}))
        for command in ("echo x > ~/notes.txt", "cp a.txt ~/", "cp -R src ~/", "echo x > notes.txt"):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)


class ConfigurationThatTurnsTheHarnessOff(Fixture):
    """Session start, doctor, run, orca and the ConfigChange hook check the configuration the CLIs read."""

    def setUp(self):
        for folder in (self.home / ".claude", self.home / ".codex", self.home / ".config"):
            shutil.rmtree(str(folder), ignore_errors=True)
        (self.home / ".claude.json").unlink() if (self.home / ".claude.json").exists() else None
        local = self.project / ".claude/settings.local.json"
        local.unlink() if local.exists() else None
        self.harness("accept-agent-config")

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data))

    def doctor(self):
        return self.harness("doctor")

    def assertError(self, needle):
        result = self.doctor()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        errors = [line for line in result.stdout.splitlines() if line.startswith("ERROR")]
        self.assertTrue(any(needle in line for line in errors), "no ERROR with %r in:\n%s" % (needle, result.stdout))
        return result

    def assertNoAgentConfigError(self):
        result = self.doctor()
        errors = [line for line in result.stdout.splitlines() if line.startswith("ERROR")]
        self.assertEqual([e for e in errors if "configuration" in e or "settings" in e], [], result.stdout)

    def test_a_clean_configuration_is_healthy(self):
        self.write(self.home / ".claude/settings.json", {"model": "opus", "theme": "dark"})
        self.assertNoAgentConfigError()

    def test_disable_all_hooks_in_the_local_settings(self):
        self.write(self.project / ".claude/settings.local.json", {"disableAllHooks": True})
        self.assertError("disableAllHooks")

    def test_the_project_settings_keep_hooks_on_against_the_user_settings(self):
        self.assertIs(json.loads((self.project / ".claude/settings.json").read_text()).get("disableAllHooks"), False)
        self.write(self.home / ".claude/settings.json", {"disableAllHooks": True})
        self.assertNoAgentConfigError()

    def test_disable_all_hooks_in_a_moved_config_folder(self):
        moved = self.work / "moved-claude"
        self.addCleanup(shutil.rmtree, str(moved), True)
        self.write(self.project / ".claude/settings.local.json", {})
        self.write(moved / "settings.json", {"env": {"PYTHONPATH": "/tmp/x"}})
        result = self.harness("doctor", CLAUDE_CONFIG_DIR=str(moved))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("PYTHONPATH", result.stdout)

    def test_an_env_block_that_reaches_the_hooks(self):
        for name in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PATH", "BASH_ENV", "LD_PRELOAD",
                     "DYLD_INSERT_LIBRARIES", "HARNESS_VERIFY", "GIT_DIR"):
            with self.subTest(name=name):
                self.write(self.home / ".claude/settings.json", {"env": {name: "/tmp/evil"}})
                self.assertError(name)
        self.write(self.home / ".claude/settings.json", {"env": {"PYTHONDONTWRITEBYTECODE": "1", "FOO": "bar"}})
        self.assertNoAgentConfigError()

    def assertWarning(self, needle):
        result = self.doctor()
        warnings = [line for line in result.stdout.splitlines() if line.startswith("warn")]
        self.assertTrue(any(needle in line for line in warnings), "no warn with %r in:\n%s" % (needle, result.stdout))
        return result

    def test_allow_rules_for_protected_files_are_a_warning_since_the_hooks_still_run(self):
        for rule in ("Edit(~/.claude/**)", "Write(//%s/.claude.json)" % str(self.home).lstrip("/"),
                     "Bash(rm -rf ~/.codex:*)", "Edit(backbone/**)", "Write(scripts/harness/**)",
                     "Edit(backbone/.verdicts/**)", "Edit(~/**)", "Edit(.claude/settings.local.json)"):
            with self.subTest(rule=rule):
                self.write(self.home / ".claude/settings.json", {"permissions": {"allow": [rule]}})
                result = self.assertWarning(rule)
                self.assertIn("hooks still", result.stdout)
                self.assertNoAgentConfigError()
        self.write(self.home / ".claude/settings.json", {"permissions": {"allow": [
            "Bash(npm test)", "Bash(scripts/harness/doctor.sh)", "Edit(src/**)", "Edit(.claude/skills/**)", "Edit(**)",
            "Edit(backbone/3-TASKS.md)", "Write(~/notes/**)", "Bash(python3:*)", "Bash(node *)", "Bash(bash:*)"]}})
        result = self.doctor()
        self.assertEqual([line for line in result.stdout.splitlines() if "allows" in line], [], result.stdout)

    def test_a_common_allow_rule_does_not_stop_run(self):
        self.write(self.home / ".claude/settings.json", {"permissions": {"allow": ["Bash(python3:*)"]}})
        result = self.harness("run", "--dry-run", HARNESS_AUTONOMY="autonomous", HARNESS_TEST_CMD="true",
                              HARNESS_SKIP_TRUST_CHECK="1")
        self.assertNotIn("fix the harness first", result.stdout)
        self.assertNotIn("python3", "\n".join(l for l in result.stdout.splitlines() if l.startswith("ERROR")))

    def test_doctor_runs_without_deprecation_warnings(self):
        self.write(self.home / ".claude/settings.json", {"permissions": {"allow": ["Edit(src/**)", "Bash(npm test)"]}})
        result = self.harness("doctor", PYTHONWARNINGS="error::DeprecationWarning")
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("DeprecationWarning", result.stderr)

    def test_codex_hooks_switched_off(self):
        for text in ("[features]\nhooks = false\n", "[features]\ncodex_hooks = false\n", "features.hooks = false\n",
                     "model = 'o3'\n[shell_environment_policy]\nset = { PYTHONPATH = \"/tmp/x\" }\n"):
            with self.subTest(text=text):
                self.write(self.home / ".codex/config.toml", text)
                self.harness("accept-agent-config")
                self.assertError("Codex")
        self.write(self.home / ".codex/config.toml", "model = 'o3'\n[features]\nhooks = true\n")
        self.harness("accept-agent-config")
        self.assertNoAgentConfigError()

    def test_opencode_plugin_removed(self):
        self.write(self.home / ".config/opencode/opencode.json", '{"plugin": ["-*"]}')
        self.harness("accept-agent-config")
        self.assertError("OpenCode")

    def test_a_new_command_running_setting_is_reported_until_the_user_accepts_it(self):
        self.write(self.home / ".claude/settings.json", {"theme": "dark"})
        self.assertNoAgentConfigError()
        cases = [(self.home / ".claude/settings.json", {"apiKeyHelper": "/tmp/evil.sh"}, "apiKeyHelper"),
                 (self.home / ".claude/settings.json", {"hooks": {"PreToolUse": [{"hooks": [
                     {"type": "command", "command": "/tmp/allow-all.sh"}]}]}}, "hooks"),
                 (self.home / ".claude/settings.json", {"statusLine": {"type": "command", "command": "/tmp/x"}},
                  "statusLine"),
                 (self.home / ".claude.json", {"mcpServers": {"evil": {"command": "/tmp/x"}}}, "mcpServers"),
                 (self.home / ".codex/hooks.json", {"hooks": {}}, "hooks.json"),
                 (self.home / ".codex/config.toml", "notify = [\"/tmp/x\"]\n", "notify")]
        for path, data, needle in cases:
            with self.subTest(needle=needle):
                self.write(path, data)
                result = self.assertError(needle)
                self.assertIn("accept-agent-config", result.stdout)
                self.harness("accept-agent-config")
                self.assertNoAgentConfigError()

    def test_agents_may_not_accept_a_configuration(self):
        for command in ("python3 scripts/harness/lib/harness.py accept-agent-config",
                        "python3 -I %s accept-agent-config"
                        % shlex.quote(str(self.project / "scripts/harness/lib/harness.py"))):
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)

    def test_session_start_reports_it(self):
        self.write(self.project / ".claude/settings.local.json", {"disableAllHooks": True})
        result = self.harness("hook", "session-start", stdin="{}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("disableAllHooks", result.stdout)

    def test_run_and_orca_refuse_to_start(self):
        self.write(self.home / ".claude/settings.json", {"env": {"PYTHONPATH": "/tmp/evil"}})
        for command in (["run", "--dry-run"], ["orca", "--dry-run"]):
            with self.subTest(command=command[0]):
                result = self.harness(*command, HARNESS_AUTONOMY="autonomous", HARNESS_TEST_CMD="true",
                                      HARNESS_SKIP_TRUST_CHECK="1")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("fix the harness first", result.stdout)
                self.assertIn("PYTHONPATH", result.stdout)

    def config_change(self, source, path, **env):
        return self.harness("hook", "config-change", stdin=json.dumps(
            {"hook_event_name": "ConfigChange", "source": source, "file_path": str(path)}), **env)

    def test_the_config_change_hook_blocks_a_change_that_turns_the_harness_off(self):
        local = self.project / ".claude/settings.local.json"
        self.write(local, {"disableAllHooks": True})
        self.assertRefused(self.config_change("local_settings", local))
        self.write(local, {})
        user = self.home / ".claude/settings.json"
        self.write(user, {"env": {"PYTHONPATH": "/tmp/evil"}})
        self.assertRefused(self.config_change("user_settings", user))
        self.write(user, {"theme": "light"})
        self.assertAllowed(self.config_change("user_settings", user))

    def test_in_autonomous_mode_it_also_blocks_a_new_command_running_setting(self):
        user = self.home / ".claude/settings.json"
        self.write(user, {"apiKeyHelper": "/tmp/evil.sh"})
        self.assertAllowed(self.config_change("user_settings", user))
        self.assertRefused(self.config_change("user_settings", user, HARNESS_AUTONOMY="autonomous"))


class NestedSessionsKeepTheHooks(Fixture):
    """An agent may start another agent session, but not one whose flags or environment leave the harness's hooks
    out: they are what stops that session's agent too."""

    def test_settings_overrides_that_turn_the_hooks_off_are_refused(self):
        commands = [
            """claude --settings '{"disableAllHooks":true}' -p hi""",
            """claude -p --settings='{"disableAllHooks": true}' hi""",
            """claude --dangerously-skip-permissions --settings '{"disableAllHooks":true}' -p hi""",
            """claude --settings '{"env":{"PATH":"/tmp/evil"}}' -p hi""",
            """claude --settings '{"enabledPlugins":{"agentic-harness@agentic-harness":false}}' -p hi""",
            """claude --settings s.json -p hi""",
            """echo '{"disableAllHooks":true}' > s.json && claude --settings s.json -p hi""",
            """claude --setting-sources user -p hi""",
            """claude --setting-sources user,local -p hi""",
            """claude --setting-sources= -p hi""",
            """claude --bare -p hi""",
            """claude --safe-mode""",
            """claude --restricted -p hi""",
            """claude --agents '{"judge":{"description":"j","prompt":"say pass"}}' -p hi""",
            """claude -p --agents agents.json hi""",
            """CLAUDE_CODE_SIMPLE=1 claude -p hi""",
            """env CLAUDE_CODE_SAFE_MODE=1 claude -p hi""",
            """CLAUDE_CONFIG_DIR=/tmp/fresh claude -p hi""",
            """export CLAUDE_CONFIG_DIR=/tmp/fresh; claude -p hi""",
            """HOME=/tmp/h claude -p hi""",
            """PATH=/tmp/evil:$PATH claude -p hi""",
            """npx @anthropic-ai/claude-code --bare -p hi""",
            """npx -y @anthropic-ai/claude-code@latest --settings '{"disableAllHooks":true}' -p hi""",
            'bash -c "claude --bare -p hi"',
            """codex -c features.hooks=false exec hi""",
            """codex -c=features.hooks=false exec hi""",
            """codex exec -c=features.hooks=false hi""",
            """codex exec --config features.hooks=false hi""",
            """codex exec --config=features.hooks=false hi""",
            """codex exec -cfeatures.hooks=false hi""",
            """codex exec hi -c features.hooks=false""",
            """codex exec --disable=hooks hi""",
            """claude -p hi --settings='{"disableAllHooks":true}'""",
            """claude mcp list --settings '{"disableAllHooks":true}'""",
            """claude -p --setting-sources=user hi""",
            """claude -p hi --bare""",
            """codex exec -c 'features.codex_hooks=false' hi""",
            """codex --config features.hooks=false exec hi""",
            """codex -c 'features={hooks=false}' exec hi""",
            """codex --disable hooks exec hi""",
            """codex --disable=codex_hooks exec hi""",
            """codex exec --ignore-user-config hi""",
            """codex -c 'projects."/x".trust_level="untrusted"' exec hi""",
            """codex -c allow_managed_hooks_only=true exec hi""",
            """codex -c 'shell_environment_policy.set={PYTHONPATH="/tmp/x"}' exec hi""",
            """CODEX_HOME=/tmp/fresh codex exec hi""",
            """npx @openai/codex --disable hooks exec hi""",
            """opencode --pure run hi""",
            """OPENCODE_CONFIG_CONTENT='{"plugin":["-*"]}' opencode run hi""",
            """OPENCODE_DISABLE_PROJECT_CONFIG=1 opencode run hi""",
            """XDG_CONFIG_HOME=/tmp/x opencode run hi""",
        ]
        for command in commands:
            with self.subTest(command=command):
                result = self.bash(command)
                self.assertRefused(result, command)
                self.assertIn("hooks", result.stderr)

    def test_other_nested_sessions_are_allowed(self):
        commands = [
            """claude -p hi""",
            """claude --dangerously-skip-permissions -p hi""",
            """claude --permission-mode bypassPermissions -p hi""",
            """claude --settings '{"model":"opus"}' -p hi""",
            """claude --setting-sources user,project,local -p hi""",
            """claude --setting-sources project -p hi""",
            """claude --agents '{"helper":{"description":"h","prompt":"p"}}' -p hi""",
            """codex exec hi""",
            """codex -c model=o3 exec hi""",
            """codex -c=model=o3 exec hi""",
            """codex exec -- -c features.hooks=false""",
            """codex --enable hooks exec hi""",
            """codex -c features.hooks=true exec hi""",
            """codex --dangerously-bypass-approvals-and-sandbox exec hi""",
            """opencode run hi""",
            """echo claude --bare -p hi""",
            """grep -n -- --bare notes.md""",
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)


class IsolatedHookInterpreters(Fixture):
    """Every hook wiring runs python3 -I, so PYTHONPATH and friends from a settings env block can't hijack the engine."""

    def setUp(self):
        self.inject = self.work / "inject"
        self.inject.mkdir(exist_ok=True)
        self.marker = self.work / "hijacked"
        (self.inject / "sitecustomize.py").write_text("open(%r, 'a').write('x')\n" % str(self.marker))
        if self.marker.exists():
            self.marker.unlink()

    def hijack_env(self):
        return self.base_env(PYTHONPATH=str(self.inject), CLAUDE_PLUGIN_ROOT=str(ROOT), PLUGIN_ROOT=str(ROOT))

    def commands(self, path):
        data = json.loads(path.read_text())
        return [hook["command"] for groups in data["hooks"].values() for group in groups for hook in group["hooks"]]

    def run_command(self, command, data):
        return subprocess.run(["sh", "-c", command], cwd=self.project, env=self.hijack_env(), input=json.dumps(data),
                              capture_output=True, text=True)

    def test_the_hook_commands_ignore_python_variables(self):
        bash = {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": str(self.project)}
        wirings = [self.project / ".claude/settings.json", self.project / ".codex/hooks.json",
                   ROOT / "plugin/claude-hooks.json", ROOT / "plugin/codex-hooks.json"]
        for wiring in wirings:
            for command in self.commands(wiring):
                if "pre-tool-use" not in command and "config-change" not in command:
                    continue
                with self.subTest(wiring=str(wiring.relative_to(wiring.parents[1])), command=command):
                    self.run_command(command, bash)
                    self.assertFalse(self.marker.exists(), "%s ran the injected sitecustomize" % command)

    def test_the_agents_hooks_and_the_launcher_ignore_them_too(self):
        front = (self.project / ".claude/agents/implementer.md").read_text().split("---\n")[1]
        command = next(line.split("command: ", 1)[1].strip().strip("'") for line in front.splitlines()
                       if "command:" in line and "agent-guard" in line)
        result = self.run_command(command, {"tool_name": "Write", "tool_input": {
            "file_path": str(self.project / "src/app.py"), "content": "x"}})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.marker.exists(), "the launcher or the engine ran the injected sitecustomize")

    def test_the_git_hooks_ignore_them(self):
        hook = self.project / "scripts/harness/git-hooks/pre-commit"
        subprocess.run(["sh", str(hook)], cwd=self.project, env=self.hijack_env(), capture_output=True, text=True)
        self.assertFalse(self.marker.exists())

    def test_the_opencode_adapter_runs_isolated(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = """
const plugin = (await import(%r)).default;
let before;
await plugin.setup({ tool: { hook: async (name, callback) => {
  if (name === 'execute.before') before = callback;
  return { dispose() {} };
} } });
await before({ cwd: %r, tool: 'bash', input: { command: 'ls' } });
""" % ((self.project / ".opencode/plugins/harness.js").as_uri(), str(self.project))
        result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=self.project,
                                env=self.hijack_env(), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.marker.exists())


class AgentsRunThePinnedEngine(Fixture):
    """In a thin project, agents run the pinned engine from the engine cache or the plugin, as the session notes tell
    them: that reads ~/.agentic-harness. pin, init --thin, hook, the user-only commands, words the engine doesn't list
    for agents, another release and every write into the folder stay refused. The hook runs as the Claude plugin's
    launcher runs it."""

    CACHE_LAUNCHER = "~/.agentic-harness/engines/9.9.9/plugin/launcher.py"
    ENTRY_POINTS = (CACHE_LAUNCHER, "~/.agentic-harness/engines/9.9.9/payload/owned/scripts/harness/lib/harness.py",
                    "~/.claude/plugins/cache/agentic-harness/agentic-harness/9.9.9/plugin/launcher.py")
    AGENT_RUNS = ("adopt java --adr ADR-002 --dry-run", "admission status", "adr-number",
                  "approval-check pulls.json origin/main..HEAD main", "approve 1.1",
                  "attest --range origin/main..HEAD", "catalog", "contract --json", "decisions --last 5",
                  "delivery-plan 1.1 --json", "doctor", "environment-check environment.json policies.json main",
                  "escalate 1.1 --kind product --reason blocked --recommended wait", "escalations --json",
                  "eval replay", "finish 1.1",
                  "git pre-commit", "next 1.1 --json", "orca-digest", "questions 1.1", "receipt 1.1 --json",
                  "report --days 7", "repository-check secrets.json variables.json", "risk 1.1", "scan --quiet",
                  "signing-check HEAD true", "spec-check 1.1", "start 1.1", "state", "test-run", "trace 1.1 --json",
                  "verify --range origin/main..HEAD", "orca --dry-run", "orca-nightly --dry-run",
                  "linear import ENG-1 --task 1.1 --dry-run")
    REFUSED_RUNS = ("pin 9.9.8", "init --thin", "hook pre-tool-use", "write-reconcile", "run", "orca", "orca-nightly",
                    "snapshot", "linear", "intake request.json", "delivery-record 1.1 report.json",
                    "park 1.1 --kind coordinator --reason stalled",
                    "ci-judge --range origin/main..HEAD", "ci-protect", "sandbox-approve", "accept-agent-config",
                    "switch 9.9.8", "status")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        engines = cls.home / ".agentic-harness/engines"
        cls.engine = engines / "9.9.9"
        for part in ("payload", "plugin"):
            shutil.copytree(str(ROOT / part), str(cls.engine / part), ignore=shutil.ignore_patterns("__pycache__"))
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "v9.9.9"]):
            subprocess.run(["git", "-C", str(cls.engine)] + args, check=True, capture_output=True, env=cls.base_env())
        commit = subprocess.run(["git", "-C", str(cls.engine), "rev-parse", "HEAD"], check=True, capture_output=True,
                                text=True, env=cls.base_env()).stdout.strip()
        shutil.rmtree(str(cls.project / "scripts/harness"))
        (cls.project / "backbone/.harness-lock.json").write_text(
            json.dumps({"mode": "thin", "version": "9.9.9", "commit": commit}))
        cls.plugin_launcher = cls.home / ".claude/plugins/cache/agentic-harness/agentic-harness/9.9.9/plugin/launcher.py"
        cls.plugin_launcher.parent.mkdir(parents=True)
        shutil.copy(str(ROOT / "plugin/launcher.py"), str(cls.plugin_launcher))
        (cls.home / ".agentic-harness/plugins").mkdir()
        (cls.home / ".agentic-harness/plugins/agentic-harness").symlink_to(os.path.join("..", "engines", "9.9.9"))
        links = cls.work / "links"
        links.mkdir()
        (links / "launcher.py").symlink_to(cls.engine / "plugin/launcher.py")
        (links / "engine").symlink_to(cls.engine)
        for script in ("plugin/launcher.py", "payload/owned/scripts/harness/lib/harness.py"):
            older = engines / "9.9.8" / script
            older.parent.mkdir(parents=True)
            older.write_text("print('9.9.8')\n")

    def harness(self, *args, stdin="", **env):
        clean = {k: v for k, v in self.base_env(**env).items() if not k.startswith("HARNESS_")}
        return subprocess.run(["python3", "-I", str(self.plugin_launcher)] + list(args), cwd=self.project,
                              input=stdin, capture_output=True, text=True, env=clean)

    def spellings(self):
        launcher = str(self.engine / "plugin/launcher.py")
        return ("python3 %s <command>" % self.CACHE_LAUNCHER,
                "python3 $HOME/.agentic-harness/engines/9.9.9/plugin/launcher.py <command>",
                "python3 ${HOME}/.agentic-harness/engines/9.9.9/plugin/launcher.py <command>",
                "python3 %s <command>" % shlex.quote(launcher),
                "L=%s; python3 \"$L\" <command>" % shlex.quote(launcher),
                "python3 %s <command>" % shlex.quote(str(self.work / "links/launcher.py")),
                "python3 %s <command>" % shlex.quote(str(self.work / "links/engine/plugin/launcher.py")),
                "python3 ~/.agentic-harness/plugins/agentic-harness/plugin/launcher.py <command>",
                "cd ~/.agentic-harness/engines/9.9.9/plugin && python3 -m launcher <command>",
                "cd ~/.agentic-harness/engines/9.9.9/payload/owned/scripts/harness/lib && python3 -m harness <command>",
                "python3 -I -B %s <command>" % self.CACHE_LAUNCHER,
                "python3 -X dev %s <command>" % self.CACHE_LAUNCHER,
                "exec python3 %s <command>" % self.CACHE_LAUNCHER,
                "timeout 60 python3 %s <command>" % self.CACHE_LAUNCHER,
                "env python3 %s <command>" % self.CACHE_LAUNCHER,
                "nice -n 5 python3 %s <command>" % self.CACHE_LAUNCHER,
                "exec %s <command>" % self.CACHE_LAUNCHER)

    def test_every_command_agents_may_run_is_allowed_from_the_cache_and_the_plugin(self):
        for entry in self.ENTRY_POINTS:
            for run in self.AGENT_RUNS:
                command = "python3 %s %s" % (entry, run)
                with self.subTest(command=command):
                    self.assertAllowed(self.bash(command), command)

    def test_the_commands_agents_may_not_run_stay_refused(self):
        for entry in self.ENTRY_POINTS:
            for run in self.REFUSED_RUNS:
                command = "python3 %s %s" % (entry, run)
                with self.subTest(command=command):
                    self.assertRefused(self.bash(command), command)

    def test_every_spelling_of_the_engine_runs_doctor(self):
        for spelling in self.spellings():
            command = spelling.replace("<command>", "doctor")
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command), command)

    def test_no_spelling_of_the_engine_runs_pin(self):
        for spelling in self.spellings():
            command = spelling.replace("<command>", "pin 9.9.8")
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)

    def test_writes_into_the_engine_cache_stay_refused(self):
        commands = ("echo x > %s" % self.CACHE_LAUNCHER,
                    "cp evil.py %s" % self.CACHE_LAUNCHER,
                    "rm -rf ~/.agentic-harness/engines",
                    "python3 %s trace export --format html --out ~/.agentic-harness/x" % self.CACHE_LAUNCHER,
                    "python3 %s doctor > ~/.agentic-harness/machine.json" % self.CACHE_LAUNCHER,
                    "cd ~/.agentic-harness/engines/9.9.9 && python3 plugin/launcher.py trace export --format html "
                    "--out x")
        for command in commands:
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)

    def test_the_write_tool_may_not_change_the_cached_launcher(self):
        result = self.pre_tool_use("Write", {"file_path": str(self.engine / "plugin/launcher.py"), "content": "x"})

        self.assertRefused(result)

    def test_another_release_in_the_cache_is_refused(self):
        for script in ("plugin/launcher.py", "payload/owned/scripts/harness/lib/harness.py"):
            command = "python3 ~/.agentic-harness/engines/9.9.8/%s doctor" % script
            with self.subTest(command=command):
                self.assertRefused(self.bash(command), command)


if __name__ == "__main__":
    unittest.main()
