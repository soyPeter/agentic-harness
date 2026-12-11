"""Lints every owned and catalog SKILL.md against the format in payload/owned/backbone/SKILLS.md.

Required rules fail the run (exit 1); missing numbered steps and a missing error-recovery section only warn.
Run it alone with:

    python3 tests/skill_lint.py [--root DIR]
"""
import argparse
import re
import sys
from pathlib import Path

SKILL_GLOBS = (
    "payload/owned/.claude/skills/*/SKILL.md",
    "catalog/*/install/.claude/skills/*/SKILL.md",
    "catalog/*/options/*/install/.claude/skills/*/SKILL.md",
)
REQUIRED_KEYS = ("name", "description", "applies-to", "last-verified")
MAX_SKILL_LINES = 200
MAX_LINKED_FILE_LINES = 320
LINKED_HEADING = "## Linked skills"

KEY_LINE = re.compile(r"^([^\s:]+):(?:\s+(.*))?$")
FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
SECTION_END = re.compile(r"^#{1,2}(\s|$)")
LINK_ITEM = re.compile(r"^\s*[-*+]\s+`([^`]+)`")
HEADING = re.compile(r"^#{1,6}\s+(.*)")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+\S|^#{1,6}\s+\d+[.)]\s+\S")
RECOVERY = re.compile(r"recover|troubleshoot|\b(when|if)\b.*\b(fails?|goes wrong|breaks?)\b", re.IGNORECASE)


def skill_files(root):
    return [path for pattern in SKILL_GLOBS for path in sorted(root.glob(pattern))]


def read_lines(path):
    pieces = path.read_text(encoding="utf-8").split("\n")
    if pieces[-1] == "":
        pieces.pop()
    return pieces


def parse_keys(lines):
    fields = {}
    for line in lines:
        match = KEY_LINE.match(line)
        if match:
            fields[match.group(1)] = (match.group(2) or "").strip()
    return fields


def split_frontmatter(lines):
    """The frontmatter's keys and the body lines, or None when the frontmatter is not first or never closed."""
    if not lines or lines[0].rstrip() != "---":
        return None
    for end in range(1, len(lines)):
        if lines[end].rstrip() == "---":
            return parse_keys(lines[1:end]), lines[end + 1:]
    return None


def closes_fence(line, fence):
    text = line.strip()
    return len(text) >= len(fence) and set(text) == {fence[0]}


def lines_outside_fences(lines):
    kept = []
    fence = None
    for line in lines:
        if fence is not None:
            if closes_fence(line, fence):
                fence = None
            continue
        match = FENCE_OPEN.match(line)
        # A backtick fence's info string cannot hold a backtick, otherwise the line is inline code.
        if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
            fence = match.group(1)
        else:
            kept.append(line)
    return kept


def frontmatter_failures(fields, folder):
    failures = ["missing frontmatter key %s" % key for key in REQUIRED_KEYS if not fields.get(key)]
    name = fields.get("name")
    if name and name != folder:
        failures.append("name '%s' does not match its folder '%s'" % (name, folder))
    return failures


def line_limit_failures(lines):
    if len(lines) > MAX_SKILL_LINES:
        return ["SKILL.md has %d lines (limit %d)" % (len(lines), MAX_SKILL_LINES)]
    return []


def linked_section(outside):
    """The lines under the Linked skills heading, or None when the heading is missing."""
    for start, line in enumerate(outside):
        if line.rstrip() == LINKED_HEADING:
            section = []
            for following in outside[start + 1:]:
                if SECTION_END.match(following):
                    break
                section.append(following)
            return section
    return None


def linked_skill_failures(outside, known):
    section = linked_section(outside)
    if section is None:
        return ["no '%s' section" % LINKED_HEADING]
    links = (LINK_ITEM.match(line) for line in section)
    return ["links to unknown skill %s" % link.group(1) for link in links if link and link.group(1) not in known]


def linked_file_failures(folder):
    failures = []
    for path in sorted(folder.glob("*.md")):
        if path.name == "SKILL.md":
            continue
        try:
            count = len(read_lines(path))
        except UnicodeDecodeError:
            failures.append("%s is not valid UTF-8" % path.name)
            continue
        if count > MAX_LINKED_FILE_LINES:
            failures.append("%s has %d lines (limit %d for a linked file)" % (path.name, count, MAX_LINKED_FILE_LINES))
    return failures


def style_warnings(outside):
    warnings = []
    if sum(1 for line in outside if NUMBERED.match(line)) < 2:
        warnings.append("no numbered steps (an ordered list or numbered headings)")
    headings = (HEADING.match(line) for line in outside)
    if not any(heading and RECOVERY.search(heading.group(1)) for heading in headings):
        warnings.append("no error-recovery section (a heading that names recovery, troubleshooting or what to do "
                        "when a step fails)")
    return warnings


def lint_skill(path, known):
    """The failures and warnings of one SKILL.md, and its line count."""
    try:
        lines = read_lines(path)
    except UnicodeDecodeError:
        return ["SKILL.md is not valid UTF-8"], [], 0
    parsed = split_frontmatter(lines)
    if parsed is None:
        failures = ["frontmatter is not the first thing in the file"] + line_limit_failures(lines)
        return failures, [], len(lines)
    fields, body = parsed
    outside = lines_outside_fences(body)
    failures = (frontmatter_failures(fields, path.parent.name) + line_limit_failures(lines)
                + linked_skill_failures(outside, known) + linked_file_failures(path.parent))
    return failures, style_warnings(outside), len(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lint the SKILL.md files of the harness.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="the repository to lint (default: the one this script is in)")
    root = parser.parse_args(argv).root
    files = skill_files(root)
    if not files:
        print("no SKILL.md found under %s" % root.as_posix())
        return 1
    known = {path.parent.name for path in files}
    failed = warned = 0
    for path in files:
        shown = path.relative_to(root).as_posix()
        failures, warnings, count = lint_skill(path, known)
        if failures:
            failed += 1
        else:
            print("ok    %s (%d lines)" % (shown, count))
        for message in failures:
            print("FAIL  %s: %s" % (shown, message))
        for message in warnings:
            print("warn  %s: %s" % (shown, message))
        warned += len(warnings)
    print("%d skills, %d with failures, %d warnings" % (len(files), failed, warned))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
