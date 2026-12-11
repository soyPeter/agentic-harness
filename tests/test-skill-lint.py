"""The skill format lint (tests/skill_lint.py): which SKILL.md files it reads, which rules fail the run and which
only warn.

The lint runs as a command on a temporary tree of skills; the tests check its exit code and its output lines, and
never import it.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parent / "skill_lint.py"
OWNED = "payload/owned/.claude/skills"
PACK = "catalog/java/install/.claude/skills"
OPTION = "catalog/java/options/junit5/install/.claude/skills"
OTHER_OPTION = "catalog/java/options/testng/install/.claude/skills"
DEMO = OWNED + "/demo/SKILL.md"

FRONT = {"name": "demo", "description": "A demo skill.", "applies-to": "any", "last-verified": "2026-12-01"}


def sections(*parts):
    return "\n".join(parts)


TITLE = "# Demo\n"
STEPS = "1. First step.\n2. Second step.\n"
RECOVERY = "## Error recovery\n\nRun the step again.\n"
LINKED = "## Linked skills\n\n- None.\n"
GOOD_BODY = sections(TITLE, STEPS, RECOVERY, LINKED)
GOOD_LINES = 19

NO_STEPS = "no numbered steps (an ordered list or numbered headings)"
NO_RECOVERY = ("no error-recovery section (a heading that names recovery, troubleshooting or what to do when a "
               "step fails)")
NOT_FIRST = "frontmatter is not the first thing in the file"
NO_LINKED = "no '## Linked skills' section"


def write_skill(root, folder="demo", base=OWNED, front=None, body=GOOD_BODY, text=None):
    """Write a good skill; `front` replaces or, with None, drops frontmatter keys; `text` replaces the whole file."""
    fields = dict(FRONT, name=folder)
    fields.update(front or {})
    head = "".join("%s: %s\n" % (key, value) for key, value in fields.items() if value is not None)
    path = Path(root, base, folder, "SKILL.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n%s---\n\n%s" % (head, body) if text is None else text, encoding="utf-8")
    return path


def run_script(script, *args):
    result = subprocess.run([sys.executable, "-B", str(script)] + list(args), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, universal_newlines=True)
    return result.returncode, result.stdout.splitlines()


def run_lint(root):
    return run_script(SCRIPT, "--root", str(root))


def with_prefix(lines, prefix):
    return [line for line in lines if line.startswith(prefix + " ")]


def ok(path, count=GOOD_LINES):
    return "ok    %s (%d lines)" % (path, count)


def fail(message, path=DEMO):
    return "FAIL  %s: %s" % (path, message)


def warn(message, path=DEMO):
    return "warn  %s: %s" % (path, message)


def summary(skills, failed, warnings):
    return "%d skills, %d with failures, %d warnings" % (skills, failed, warnings)


class SkillLint(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="skill lint ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_a_good_skill_passes(self):
        write_skill(self.root)

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO), summary(1, 0, 0)])

    def test_without_a_root_the_lint_reads_the_repository_the_script_is_in(self):
        script = self.root / "tests" / "skill_lint.py"
        script.parent.mkdir()
        shutil.copy(SCRIPT, script)
        write_skill(self.root)

        code, lines = run_script(script)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO), summary(1, 0, 0)])

    def test_a_missing_frontmatter_key_fails(self):
        for key in FRONT:
            with self.subTest(key=key):
                write_skill(self.root, front={key: None})

                code, lines = run_lint(self.root)

                self.assertEqual(code, 1)
                self.assertEqual(with_prefix(lines, "FAIL"), [fail("missing frontmatter key %s" % key)])
                self.assertEqual(with_prefix(lines, "ok"), [])

    def test_an_empty_frontmatter_key_fails(self):
        for key in FRONT:
            with self.subTest(key=key):
                write_skill(self.root, front={key: ""})

                code, lines = run_lint(self.root)

                self.assertEqual(code, 1)
                self.assertEqual(with_prefix(lines, "FAIL"), [fail("missing frontmatter key %s" % key)])
                self.assertEqual(with_prefix(lines, "ok"), [])

    def test_a_name_that_differs_from_the_folder_fails(self):
        write_skill(self.root, front={"name": "other"})

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("name 'other' does not match its folder 'demo'")])

    def test_a_missing_name_is_not_also_a_mismatch(self):
        write_skill(self.root, front={"name": None})

        _, lines = run_lint(self.root)

        self.assertEqual(with_prefix(lines, "FAIL"), [fail("missing frontmatter key name")])

    def test_a_frontmatter_that_is_not_first_or_not_closed_fails_and_skips_the_other_checks(self):
        keys = "name: demo\ndescription: d\napplies-to: any\nlast-verified: 2026-12-01\n"
        cases = {"text before it": "Intro\n---\n" + keys + "---\n\n" + GOOD_BODY,
                 "never closed": "---\n" + keys + "\n" + GOOD_BODY}
        for label, text in cases.items():
            with self.subTest(label):
                write_skill(self.root, text=text)

                code, lines = run_lint(self.root)

                self.assertEqual(code, 1)
                self.assertEqual(lines, [fail(NOT_FIRST), summary(1, 1, 0)])

    def test_the_line_limit_is_still_checked_when_the_frontmatter_is_not_first(self):
        write_skill(self.root, text="Intro\n" + "filler\n" * 200)

        _, lines = run_lint(self.root)

        self.assertEqual(with_prefix(lines, "FAIL"), [fail(NOT_FIRST), fail("SKILL.md has 201 lines (limit 200)")])
        self.assertEqual(with_prefix(lines, "warn"), [])

    def test_a_skill_of_201_lines_fails(self):
        write_skill(self.root, body=GOOD_BODY + "More.\n" * (201 - GOOD_LINES))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("SKILL.md has 201 lines (limit 200)")])

    def test_a_skill_over_the_line_limit_is_not_also_checked_as_a_linked_file(self):
        write_skill(self.root, body=GOOD_BODY + "More.\n" * (321 - GOOD_LINES))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("SKILL.md has 321 lines (limit 200)")])

    def test_a_skill_with_two_failed_rules_counts_once_in_the_summary(self):
        write_skill(self.root, front={"name": "other", "description": None})

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(lines, [fail("missing frontmatter key description"),
                                 fail("name 'other' does not match its folder 'demo'"), summary(1, 1, 0)])

    def test_a_skill_with_two_warnings_counts_both_in_the_summary(self):
        write_skill(self.root, body=sections(TITLE, LINKED))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO, GOOD_LINES - 7), warn(NO_STEPS), warn(NO_RECOVERY), summary(1, 0, 2)])

    def test_a_last_line_without_a_newline_is_counted(self):
        write_skill(self.root, body=GOOD_BODY + "More.\n" * (200 - GOOD_LINES) + "Last.")

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("SKILL.md has 201 lines (limit 200)")])

    def test_a_skill_of_200_lines_passes(self):
        write_skill(self.root, body=GOOD_BODY + "More.\n" * (200 - GOOD_LINES))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO, 200), summary(1, 0, 0)])

    def test_a_missing_error_recovery_section_only_warns(self):
        write_skill(self.root, body=sections(TITLE, STEPS, LINKED))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO, GOOD_LINES - 4), warn(NO_RECOVERY), summary(1, 0, 1)])

    def test_headings_that_name_recovery_satisfy_the_check(self):
        for heading in ("## Troubleshooting", "## Recovering from a failed run", "### When a step fails",
                        "## If the build breaks", "## If something goes wrong"):
            with self.subTest(heading):
                write_skill(self.root, body=sections(TITLE, STEPS, heading + "\n\nText.\n", LINKED))

                code, lines = run_lint(self.root)

                self.assertEqual(code, 0)
                self.assertEqual(with_prefix(lines, "warn"), [])

    def test_text_that_is_not_a_recovery_heading_does_not_satisfy_the_check(self):
        cases = {"a heading inside a fenced code block": "```\n## Troubleshooting\n```\n",
                 "the word in a paragraph": "Recover the data by hand when a step fails.\n",
                 "the words inside other words": "## Modified failsafes\n"}
        for label, text in cases.items():
            with self.subTest(label):
                write_skill(self.root, body=sections(TITLE, STEPS, text, LINKED))

                code, lines = run_lint(self.root)

                self.assertEqual(code, 0)
                self.assertEqual(with_prefix(lines, "warn"), [warn(NO_RECOVERY)])

    def test_missing_numbered_steps_only_warn(self):
        write_skill(self.root, body=sections(TITLE, RECOVERY, LINKED))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO, GOOD_LINES - 3), warn(NO_STEPS), summary(1, 0, 1)])

    def test_what_counts_as_numbered_steps(self):
        cases = {
            "one item": ("1. Only step.\n", True),
            "two items with a parenthesis": ("1) First.\n2) Second.\n", False),
            "indented items": ("  1. a\n  2. b\n", False),
            "numbered headings": ("## 1. Fetch\n\ntext\n\n## 2. Build\n", False),
            "items inside a backtick fence": ("```\n1. a\n2. b\n```\n", True),
            "items inside a tilde fence": ("~~~\n1. a\n2. b\n~~~\n", True),
            "items after a fence that closes": ("```\ncode\n```\n1. a\n2. b\n", False),
            "inline code that is not a fence": ("```code```\n1. a\n2. b\n", False),
        }
        for label, (steps, warns) in cases.items():
            with self.subTest(label):
                write_skill(self.root, body=sections(TITLE, steps, RECOVERY, LINKED))

                code, lines = run_lint(self.root)

                self.assertEqual(code, 0)
                self.assertEqual(with_prefix(lines, "warn"), [warn(NO_STEPS)] if warns else [])

    def test_a_missing_linked_skills_section_fails(self):
        write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail(NO_LINKED)])

    def test_a_linked_skills_heading_inside_a_fenced_code_block_does_not_count(self):
        write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY, "```\n## Linked skills\n\n- `demo`\n```\n"))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail(NO_LINKED)])

    def test_a_fence_that_is_never_closed_hides_the_rest_of_the_file(self):
        write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY, "```\nopen\n\n## Linked skills\n"))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail(NO_LINKED)])

    def test_backticked_text_that_does_not_start_a_list_item_is_not_a_link(self):
        linked = "## Linked skills\n\n- The language skill, see `ghost`.\n\n`ghost` starts a paragraph.\n"
        write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY, linked))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(with_prefix(lines, "FAIL"), [])

    def test_the_linked_skills_section_ends_at_a_level_1_or_2_heading_only(self):
        item = "\n- `ghost`: not a link here.\n"
        cases = {"a level 2 heading": ("## Linked skills\n\n- None.\n\n## Other\n" + item, []),
                 "a level 1 heading": ("## Linked skills\n\n- None.\n\n# Other\n" + item, []),
                 "a level 3 heading": ("## Linked skills\n\n### More\n" + item,
                                       [fail("links to unknown skill ghost")])}
        for label, (linked, failures) in cases.items():
            with self.subTest(label):
                write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY, linked))

                code, lines = run_lint(self.root)

                self.assertEqual(code, 1 if failures else 0)
                self.assertEqual(with_prefix(lines, "FAIL"), failures)

    def test_a_link_to_an_unknown_skill_fails(self):
        write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY, "## Linked skills\n\n- `ghost`: not there.\n"))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("links to unknown skill ghost")])

    def test_a_link_to_a_catalog_skill_passes(self):
        write_skill(self.root, body=sections(TITLE, STEPS, RECOVERY, "## Linked skills\n\n- `java`: the pack.\n"))
        write_skill(self.root, "java", base=PACK)

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(with_prefix(lines, "FAIL"), [])
        self.assertEqual(lines[-1], summary(2, 0, 0))

    def test_a_linked_file_of_321_lines_fails(self):
        write_skill(self.root).with_name("notes.md").write_text("line\n" * 321)

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("notes.md has 321 lines (limit 320 for a linked file)")])

    def test_a_linked_file_of_320_lines_passes(self):
        write_skill(self.root).with_name("notes.md").write_text("line\n" * 320)

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(DEMO), summary(1, 0, 0)])

    def test_a_linked_file_that_is_not_valid_utf_8_fails(self):
        write_skill(self.root).with_name("notes.md").write_bytes(b"\xff\xfe")

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(with_prefix(lines, "FAIL"), [fail("notes.md is not valid UTF-8")])

    def test_a_skill_with_a_failure_and_a_warning_reports_both(self):
        write_skill(self.root, front={"name": "other"}, body=sections(TITLE, STEPS, LINKED))

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(lines, [fail("name 'other' does not match its folder 'demo'"), warn(NO_RECOVERY),
                                 summary(1, 1, 1)])

    def test_catalog_pack_and_option_skills_are_linted(self):
        write_skill(self.root, "java", base=PACK)
        write_skill(self.root, "java-test", base=OPTION)

        code, lines = run_lint(self.root)

        self.assertEqual(code, 0)
        self.assertEqual(lines, [ok(PACK + "/java/SKILL.md"), ok(OPTION + "/java-test/SKILL.md"), summary(2, 0, 0)])

    def test_two_option_skills_with_the_same_folder_name_are_both_linted(self):
        write_skill(self.root, "java-test", base=OPTION)
        write_skill(self.root, "java-test", base=OTHER_OPTION, front={"name": "other"})

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(lines, [ok(OPTION + "/java-test/SKILL.md"),
                                 fail("name 'other' does not match its folder 'java-test'",
                                      OTHER_OPTION + "/java-test/SKILL.md"),
                                 summary(2, 1, 0)])

    def test_a_skill_that_is_not_valid_utf_8_fails_and_nothing_else_is_checked(self):
        write_skill(self.root).write_bytes(b"\xff\xfe")

        code, lines = run_lint(self.root)

        self.assertEqual(code, 1)
        self.assertEqual(lines, [fail("SKILL.md is not valid UTF-8"), summary(1, 1, 0)])

    def test_a_tree_without_a_skill_fails(self):
        for root in (self.root, self.root / "missing"):
            with self.subTest(root=root.name):
                code, lines = run_lint(root)

                self.assertEqual(code, 1)
                self.assertEqual(lines, ["no SKILL.md found under %s" % root.as_posix()])


if __name__ == "__main__":
    unittest.main()
