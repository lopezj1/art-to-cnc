"""Checks for the art-to-cnc plugin, standard library only.

`claude plugin validate .` is the reference check; these repeat the rules that matter here
(manifest fields, names, the "./" source, skill frontmatter), check that every
`${CLAUDE_PLUGIN_ROOT}/...` path a skill names exists, and run both SVG scripts on a sample.

Run: python -m unittest discover -s tests
"""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILLS = ["acrylic-engrave", "layered-sign"]
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RESERVED_PREFIXES = ("claude-", "anthropic-", "anthropics-", "cc-plugin-")
RESERVED = {"claude", "anthropic", "anthropics", "claude-code", "claude-mods"}
SKILL_KEYS = {
    "name", "description", "when_to_use", "argument-hint", "arguments",
    "disable-model-invocation", "user-invocable", "allowed-tools", "disallowed-tools",
    "model", "effort", "context", "agent", "background", "hooks", "paths", "shell",
    "metadata", "license", "compatibility",
}  # fmt: skip
PLUGIN_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^`\s\"*<>…]+)")
SAMPLE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 432 432" width="432" height="432">
<path d="M 10 10 L 50 10" stroke="#000000" fill="none"/>
<path d="M 50.2 10 L 90 40" stroke="#000000" fill="none"/>
<path d="M 200 200 L 210 200" stroke="#000000" fill="none"/>
<path d="M 0 0 L 432 0 L 432 432 Z" stroke="#ff0000" fill="none"/>
</svg>
"""


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _frontmatter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path}: frontmatter must open on line 1"
    head, sep, body = text[4:].partition("\n---\n")
    assert sep, f"{path}: frontmatter is not closed"
    fields = {}
    for line in head.splitlines():
        key, colon, value = line.partition(":")
        assert colon and key == key.strip(), f"{path}: not a simple 'key: value' line: {line!r}"
        fields[key] = value.strip()
    return fields, body


class PluginTest(unittest.TestCase):
    def check_name(self, name):
        self.assertRegex(name, KEBAB)
        self.assertNotIn(name, RESERVED)
        self.assertFalse(name.startswith(RESERVED_PREFIXES), name)

    def test_manifest(self):
        plugin = _json(REPO / ".claude-plugin" / "plugin.json")
        self.check_name(plugin["name"])
        self.assertTrue(plugin["description"] and plugin["author"]["name"])
        # No fixed version: updates follow the commit.
        self.assertNotIn("version", plugin)
        self.assertEqual(plugin["license"], "MIT")
        self.assertTrue((REPO / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"))
        for key in ("skills", "commands", "agents", "hooks", "mcpServers"):
            self.assertNotIn(key, plugin, "the plugin relies on the default layout")

    def test_icon(self):
        svg = (REPO / ".claude-plugin" / "icon.svg").read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 128 128"', svg)
        self.assertNotIn("<script", svg)

    def test_marketplace(self):
        market = _json(REPO / ".claude-plugin" / "marketplace.json")
        plugin = _json(REPO / ".claude-plugin" / "plugin.json")
        self.assertTrue(market["owner"]["name"] and market["description"])
        (entry,) = market["plugins"]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["source"], "./")
        self.assertNotIn("version", entry)

    def test_no_stray_components(self):
        """Claude Code auto-loads these from the plugin root; none are meant to ship."""
        for name in ("commands", "agents", "hooks", "output-styles", ".mcp.json", ".lsp.json"):
            self.assertFalse((REPO / name).exists(), name)

    def test_skills_present(self):
        self.assertEqual(sorted(p.name for p in (REPO / "skills").iterdir()), sorted(SKILLS))

    def test_skill_frontmatter(self):
        for skill in SKILLS:
            with self.subTest(skill=skill):
                fields, body = _frontmatter(REPO / "skills" / skill / "SKILL.md")
                self.assertLessEqual(set(fields), SKILL_KEYS)
                self.assertEqual(fields["name"], skill)
                self.check_name(skill)
                desc = fields["description"]
                self.assertTrue(50 < len(desc) <= 1024 and "<" not in desc and ">" not in desc)
                for value in fields.values():
                    if len(value) > 1 and value[0] == value[-1] == '"':
                        self.assertTrue('"' not in value[1:-1] and "\\" not in value, value)
                        continue
                    self.assertTrue(": " not in value and " #" not in value, value)
                    self.assertFalse(value and value[0] in "'\"[]{}>|*&!%@`#,?:-", value)
                self.assertTrue(body.lstrip().startswith("# "))

    def test_skill_paths_exist(self):
        for skill in SKILLS:
            with self.subTest(skill=skill):
                _, body = _frontmatter(REPO / "skills" / skill / "SKILL.md")
                paths = PLUGIN_PATH.findall(body)
                self.assertTrue(paths, "the skills run the plugin's SVG scripts")
                missing = [p for p in paths if not (REPO / p).exists()]
                self.assertFalse(missing, missing)

    def test_scripts_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.svg"
            src.write_text(SAMPLE_SVG, encoding="utf-8", newline="\n")
            run = [sys.executable, "-I"]
            opt = subprocess.run(
                [*run, REPO / "scripts" / "svg_engrave_optimize.py", src, Path(tmp) / "o.svg",
                 "--upi", "72"],
                capture_output=True, text=True, encoding="utf-8", check=True,
            )  # fmt: skip
            self.assertIn("engrave paths 3 -> 2", opt.stdout)
            subprocess.run([*run, REPO / "scripts" / "svg_pt_to_cc.py", src], check=True,
                           capture_output=True)  # fmt: skip
            out = src.read_text(encoding="utf-8")
            self.assertIn('width="6in"', out)
            self.assertIn("data-cc-scaled", out)


if __name__ == "__main__":
    unittest.main()
