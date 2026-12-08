"""The command guard and the programs interpreters run (backbone/HOOKS.md, Shell checks): a program that writes a file
of the project is refused, because that change belongs to Write and Edit, where the gates see it. A program that only
reads, or that writes outside the project, runs. Driven through the pre-tool-use hook only (JSON on stdin), in a
full install in a throwaway repository. The property needs hypothesis.
"""
import shlex
import unittest

from factory_fixture import Project
from hypothesis_profiles import examples

try:
    from hypothesis import example, given, settings, strategies as st
except ImportError:
    given = None

FILE_TOOLS_HINT = "use the Write/Edit tools"
PROTECTED = ("That python3 one-liner writes to harness-protected paths (backbone/, scripts/harness/, .claude/, git "
             "hooks, harness-attest.pub, the sandbox's definition); use the Write/Edit tools so the gates see the "
             "change.")
ENGINE_FILE = "payload/owned/scripts/harness/lib/sandbox.py"
REWRITE = 'p = "%s"\ns = open(p).read()\nopen(p, "w").write(s.replace("1", "2"))\n'
FIX = REWRITE % "src/app.py"
READ = 'print(open("src/app.py").read())\n'
REPORT = 'import sys\ntext = open("src/app.py").read()\nopen(sys.argv[1], "w").write(text.upper())\n'
BUILD = 'from pathlib import Path\nPath("src/generated.py").write_text("y = 1\\n")\n'
HELPER = ('def sub(path, old, new):\n    s = open(path).read()\n    open(path, "w").write(s.replace(old, new))\n\n'
          'sub("src/app.py", "1", "2")\n')
INLINE_WRITE = "python3 -c 'open(\"src/app.py\", \"w\").write(\"x = 2\\n\")'"
REWRITE_EACH = ('import glob\nfor name in glob.glob("src/*.py"):\n    text = open(name).read()\n'
                '    open(name, "w").write(text.replace("1", "2"))\n')
# The fixture's home folder is beside its project. %s: the project folder's name.
INTO_THE_PROJECT_FROM_HOME = ('import os\ntarget = os.path.join(os.environ["HOME"], "..", "%s", "src", "app.py")\n'
                              'open(target, "w").write("x = 2\\n")\n')
# Each reads a file of the project and writes outside it: under the temp folder or the home folder the environment
# names. %s: the expression for the file written.
SUMMARY_IN_TEMP = ('import os, tempfile\nout = os.path.join(os.environ.get("TMPDIR", "/tmp"), "summary.txt")\n'
                   'with open(out, "w") as f:\n    f.write(open("src/app.py").read())\n')
SUMMARY_IN_HOME = ('from pathlib import Path\ncache = Path.home() / ".cache" / "probe" / "summary.txt"\n'
                   'cache.write_text(Path("src/app.py").read_text())\n')
PYTHON_SUMMARY = "python3 -c 'import os, pathlib; open(%s, \"w\").write(open(\"src/app.py\").read())'"
NODE_SUMMARY = ("node -e 'const fs = require(\"fs\"), os = require(\"os\"), path = require(\"path\"); "
                "fs.writeFileSync(%s, fs.readFileSync(\"src/app.py\"))'")
RUBY_SUMMARY = "ruby -e 'File.write(%s, File.read(\"src/app.py\"))'"
SUMMARIES_OUTSIDE = (
    PYTHON_SUMMARY % 'os.path.join(os.getenv("TMPDIR"), "s.txt")',
    PYTHON_SUMMARY % 'os.environ["TMP"] + "/s.txt"',
    PYTHON_SUMMARY % 'os.path.join(os.environ.get("HOME"), ".cache", "s.txt")',
    PYTHON_SUMMARY % 'os.path.join(os.getenv("HOME"), ".cache", "s.txt")',
    PYTHON_SUMMARY % 'pathlib.Path.home() / ".cache" / "s.txt"',
    NODE_SUMMARY % 'path.join(process.env.TMPDIR, "s.txt")',
    NODE_SUMMARY % 'path.join(os.homedir(), ".cache", "s.txt")',
    NODE_SUMMARY % 'path.join(process.env.HOME, ".cache", "s.txt")',
    RUBY_SUMMARY % 'File.join(ENV["TEMP"], "s.txt")',
    RUBY_SUMMARY % 'File.join(Dir.home, ".cache", "s.txt")',
    RUBY_SUMMARY % 'File.join(ENV["HOME"], ".cache", "s.txt")')
# A pattern of a regular expression, in a program whose target comes from its input: it names no file here.
MATCHES_NAMES = ('import re, sys\nout = sys.stdin.readline().strip()\n'
                 'open(out, "w").write(str(re.findall(r"[a-z]*[.]py", "a.py b.py")))\n')


class Fixture(object):
    """A project with a few committed files, and a scripts folder beside it: in a temp folder, outside the project."""

    def __init__(self, add_cleanup):
        self.project = Project("interpreter writes ")
        add_cleanup(self.project.cleanup)
        self.root, self.scripts, self.calls = self.project.path, self.project.base / "scripts", 0
        for name, text in (("src/app.py", "x = 1\n"), ("docs/notes.md", "# Notes\n"), ("docs/data.json", "{}\n"),
                           ("tools/build.py", BUILD), (ENGINE_FILE, "limit = 1\n")):
            self.write(self.root / name, text)
        self.project.commit("feat: the project's files")
        self.write(self.root / "scratch/probe.py", FIX)
        for name, text in (("fix.py", FIX), ("read.py", READ), ("report.py", REPORT)):
            self.write(self.scripts / name, text)
        self.tool_repo = self.project.base / "tool-repo"
        self.write(self.tool_repo / "emit.py", REPORT)
        self.project.command("git", "init", "-q", "-b", "main", cwd=self.tool_repo)
        self.project.command("git", "add", "-A", cwd=self.tool_repo)
        self.project.command("git", "commit", "-qm", "feat: a tool of another repository", cwd=self.tool_repo)

    @staticmethod
    def write(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def script(self, name):
        return shlex.quote(str(self.scripts / name))

    def call(self, tool, tool_input, event="pre-tool-use"):
        """The hook's answer to an agent's tool call, in a session of its own: a refused command's other forms are
        refused as rephrasings within a session."""
        self.calls += 1
        session = "call-%d" % self.calls
        return self.project.hook(event, {"session_id": session, "agent_id": session, "tool_name": tool,
                                         "tool_input": tool_input})

    def bash(self, command):
        return self.call("Bash", {"command": command})


def heredoc(opening, body):
    return "%s <<'EOF'\n%sEOF" % (opening, body)


class InterpreterWrites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = Fixture(cls.addClassCleanup)

    def assertRefused(self, result, *needles):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        for needle in needles:
            self.assertIn(needle, result.stderr)

    def assertAllowed(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_program_that_writes_a_harness_file_is_refused_in_a_heredoc_and_in_a_script(self):
        fixture, program = self.fixture, REWRITE % ENGINE_FILE

        read_from_stdin = fixture.bash(heredoc("python3 -", program))
        written_then_run = fixture.bash("%s\npython3 %s" % (heredoc("cat > %s" % fixture.script("edit1.py"), program),
                                                            fixture.script("edit1.py")))

        self.assertRefused(read_from_stdin, "That python3 script writes to harness-protected paths", FILE_TOOLS_HINT)
        self.assertRefused(written_then_run, "writes to harness-protected paths", FILE_TOOLS_HINT)

    def test_a_program_that_writes_a_project_file_is_refused(self):
        fixture = self.fixture
        script, root = fixture.script, str(fixture.root)
        written = "%s\npython3 %s"
        app, hint = ("src/app.py", FILE_TOOLS_HINT), (FILE_TOOLS_HINT,)
        commands = (
            (INLINE_WRITE, app),
            (heredoc("python3 -", FIX), app),
            ("python3 - <<< 'open(\"src/app.py\", \"w\").write(\"x = 2\\n\")'", app),
            (written % (heredoc("cat > %s" % script("edit1.py"), FIX), script("edit1.py")), app + ("edit1.py",)),
            (written % (heredoc("cat > edit1.py", FIX), "edit1.py"), app),
            (written % ("cat <<'EOF' > %s\n%sEOF" % (script("edit2.py"), FIX), script("edit2.py")), app),
            (written % ("tee %s <<'EOF' >/dev/null\n%sEOF" % (script("t.py"), FIX), script("t.py")), app),
            ("printf 'open(\"src/app.py\", \"w\").write(\"x = 2\")\\n' > %s && python3 %s" % (script("e.py"),
                                                                                           script("e.py")), app),
            ("cp %s %s && python3 %s" % (script("fix.py"), script("fix2.py"), script("fix2.py")),
             ("the hooks can't read", "fix2.py")),
            ("python3 %s" % script("fix.py"), app + ("fix.py",)),
            ("python3 -B -I %s" % script("fix.py"), app),
            ("env python3 %s" % script("fix.py"), app),
            ("CODE='open(\"src/app.py\", \"w\").write(\"x\")'; python3 -c \"$CODE\"", app),
            ("python3 -c \"$(cat %s)\"" % script("fix.py"), ("the hooks can't resolve to text",)),
            ("timeout 5 " + INLINE_WRITE, app),
            ("bash -c 'python3 -c \"open(\\\"src/app.py\\\", \\\"w\\\").write(\\\"x\\\")\"'", app),
            ("node -e 'require(\"fs\").writeFileSync(\"src/app.py\", \"x\")'", app),
            ("ruby -e 'File.write(\"src/app.py\", \"x\")'", app),
            ("perl -e 'open(my $fh, \">\", \"src/app.py\"); print $fh \"x\"'", app),
            ("python3 -c 'import sys; open(sys.argv[1], \"w\").write(\"x\")' src/app.py", app),
            ("python3 -c 'from pathlib import Path; Path(\"src/new.py\").write_text(\"x\")'", hint + ("src/new.py",)),
            ("python3 -c 'import os; os.remove(\"src/app.py\")'", app),
            ("python3 -c 'import shutil; shutil.copy(\"/etc/hosts\", \"src/app.py\")'", app),
            ("cd src && python3 -c 'open(\"app.py\", \"w\").write(\"x\")'", app),
            ("python3 -c 'open(\"%s/src/app.py\", \"w\").write(\"x\")'" % root, app),
            (heredoc("python3 -", HELPER), app + ("can't work out",)),
            ("python3 %s src/app.py" % script("report.py"), app),
            ("python3 -c 'import os; p = os.path.join(\"src\", \"app.py\"); open(p, mode=\"a\").write(\"x\")'", app),
            ("python3 -c 'from pathlib import Path; (Path(\"src\") / \"app.py\").open(\"w\").write(\"x\")'", app),
            (heredoc("python3 -", 'for name in ["docs/notes.md", "src/app.py"]:\n    open(name, "w").write("")\n'),
             hint + ("docs/notes.md",)),
            ("python3 -c 'from pathlib import Path; Path(\"src/app.py\").unlink()'", app),
            ("python3 -c 'import shutil; shutil.move(\"src/app.py\", \"/tmp/app.py\")'", app),
            ("python3 -c 'import os; open(\"src/gen_\" + str(os.getpid()) + \".py\", \"w\").write(\"x\")'",
             hint + ("src/gen_*",)),
            ("node -e 'const fs = require(\"fs\"); fs.renameSync(\"src/app.py\", \"src/b.py\")'", app),
            ("ruby -e 'File.open(\"src/app.py\", \"w\") { |f| f.write(\"x\") }'", app),
            ("perl -e 'unlink \"src/app.py\"'", app),
            ("cd src && " + heredoc("python3 -", 'open("app.py", "w").write("x")\n'), app),
            ("echo 'print(1)' >> %s && python3 %s" % (script("more.py"), script("more.py")),
             ("the hooks can't read", "more.py")),
            (heredoc("python3 -", REWRITE_EACH), hint + ("can't work out", "names src/*.py in this project")),
            (heredoc("python3 -", INTO_THE_PROJECT_FROM_HOME % fixture.root.name),
             ("writes src/app.py, a file of this project",)),
        )
        for command, needles in commands:
            with self.subTest(command=command):
                self.assertRefused(fixture.bash(command), *needles)

    def test_a_program_that_only_reads_or_writes_outside_the_project_runs(self):
        fixture = self.fixture
        script, out = fixture.script, str(fixture.scripts / "out.txt")
        renames_a_column = ('# rename the columns; unlink and replace nothing\nimport pandas\n'
                            'frame = pandas.read_csv("src/app.py")\nprint(frame.rename(columns={"a": "b"}))\n')
        writes_a_temp_file = ('import os, tempfile\ntarget = os.path.join(tempfile.mkdtemp(), "out.txt")\n'
                              'open(target, "w").write(open("src/app.py").read())\n')
        writes_in_a_temp_folder = ('import pathlib, tempfile\nwith tempfile.TemporaryDirectory() as folder:\n'
                                   '    copy = pathlib.Path(folder) / "app.py"\n'
                                   '    copy.write_text(open("src/app.py").read())\n')
        changes_text_only = ('import datetime\ntext = open("src/app.py", "rb").read().decode()\n'
                             'print("x = 1".replace("1", "2"), text.replace("1", "2"))\n'
                             'print(datetime.datetime.now().replace(year=2020))\n')
        commands = (
            "python3 -c 'print(open(\"src/app.py\").read())'",
            "python3 -c 'import json; print(json.dumps({\"a\": 1}))'",
            heredoc("python3 -", 'text = open("src/app.py").read()\nprint(text.replace("1", "2"))\n'),
            heredoc("python3 -", renames_a_column),
            "python3 -c 'open(\"%s\", \"w\").write(open(\"src/app.py\").read())'" % out,
            heredoc("python3 -", writes_a_temp_file),
            heredoc("python3 -", writes_in_a_temp_folder),
            heredoc("python3 -", changes_text_only),
            "python3 -m json.tool docs/data.json",
            "python3 tools/build.py",
            "python3 scratch/probe.py",
            "python3 -c 'print(1)' > out.txt",
            "N=3; python3 -c \"print($N * 2)\"",
            "python3 -c \"print($((1 + 2)))\"",
            "python3 %s" % script("read.py"),
            "python3 %s %s" % (script("report.py"), script("out.txt")),
            "cd %s && python3 fix.py" % shlex.quote(str(fixture.scripts)),
            "python3 %s src/app.py" % shlex.quote(str(fixture.tool_repo / "emit.py")),
            "node -e 'console.log(require(\"fs\").readFileSync(\"src/app.py\", \"utf8\"))'",
            heredoc("cat > %s" % script("notes.txt"), 'open("src/app.py", "w").write("x") rewrites the file\n'),
            "%s\npython3 %s" % (heredoc("cat > %s" % script("hello.py"), 'print("hi")\n'), script("hello.py")),
            "%s\nchmod +x %s && python3 %s" % (heredoc("cat > %s" % script("hello.py"), 'print("hi")\n'),
                                               script("hello.py"), script("hello.py")),
            heredoc("python3 -", MATCHES_NAMES),
            heredoc("python3 -", SUMMARY_IN_TEMP),
            heredoc("python3 -", SUMMARY_IN_HOME),
        ) + SUMMARIES_OUTSIDE
        for command in commands:
            with self.subTest(command=command):
                self.assertAllowed(fixture.bash(command))

    def test_a_program_the_checks_cannot_follow_gets_an_answer_within_the_hooks_time(self):
        deep = "open(" + "Path(" * 3000 + '"src/app.py"' + ")" * 3000 + ', "w")'
        programs = (
            'open(("src/app.py", "w"',
            'p = "src/app.py\nopen(p, "w").write("""x',
            "\x01\x7f� ) ] } open( [ {",
            "x = " + '"a" + ' * 40000 + '"b"',
            deep,
            "'''" * 30000 + "/*" * 30000 + "open(p, 'w')",
            "open(" * 60000,
            " " * 200000 + "as " + "a" * 200000 + "=>",
            'open(p, "w")\nq = ["%s", "%s", "%s"]' % ("*/" * 400 + "*.py", "*a" * 400 + ".py", "[" * 900 + ".py"),
        )
        for index, program in enumerate(programs):
            for runtime in ("python3", "node"):
                with self.subTest(program=index, runtime=runtime):
                    result = self.fixture.bash(heredoc("%s -" % runtime, program + "\n"))

                    self.assertIn(result.returncode, (0, 2), result.stderr[-2000:])
                    self.assertNotIn("ran out of time", result.stderr)

    def test_the_file_tools_keep_their_gates(self):
        fixture = self.fixture
        session = "file-tools"
        fixture.project.hook("post-tool-use", {"session_id": session, "agent_id": session, "tool_name": "Skill",
                                               "tool_input": {"skill": "code-quality"}})

        code = fixture.project.hook("pre-tool-use", {
            "session_id": session, "agent_id": session, "tool_name": "Write",
            "tool_input": {"file_path": str(fixture.root / "src/app.py"), "content": "x = 2\n"}})
        contracts = fixture.call("Write", {"file_path": str(fixture.root / "backbone/tools.conf"), "content": "x\n"})

        self.assertAllowed(code)
        self.assertRefused(contracts, "Harness blocked this change to backbone/tools.conf: the tool contracts decide "
                                      "what agents may run, so only the user changes them.")

    def test_a_program_that_writes_a_protected_path_is_refused_once_as_before(self):
        result = self.fixture.bash("python3 -c 'open(\"backbone/notes.md\", \"w\").write(\"x\")'")

        self.assertRefused(result, "  - " + PROTECTED)
        self.assertEqual(result.stderr.count("\n  - "), 1, result.stderr)


@unittest.skipIf(given is None, "hypothesis is not installed (pip install -r tests/requirements.txt)")
class InterpreterWriteProperties(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = Fixture(cls.addClassCleanup)

    if given is not None:
        # Letters that can't spell a name another shell check refuses on sight (runpy, the engine's scripts).
        NAME = st.from_regex(r"[a-f]{1,6}", fullmatch=True)

        @settings(max_examples=examples(20), deadline=None)
        @given(folders=st.lists(NAME, min_size=0, max_size=3), name=NAME, suffix=st.sampled_from((".py", ".md", "")))
        @example(folders=["src"], name="app", suffix=".py")
        @example(folders=[], name="readme", suffix="")
        def test_writing_a_file_of_the_project_is_refused_and_reading_it_runs(self, folders, name, suffix):
            path = "/".join(folders + [name + suffix])

            written = self.fixture.bash("python3 -c 'open(\"%s\", \"w\").write(\"x\")'" % path)
            read = self.fixture.bash("python3 -c 'print(open(\"%s\").read())'" % path)

            self.assertEqual(written.returncode, 2, written.stdout + written.stderr)
            self.assertIn("writes %s, a file of this project" % path, written.stderr)
            self.assertEqual(read.returncode, 0, read.stdout + read.stderr)


if __name__ == "__main__":
    unittest.main()
