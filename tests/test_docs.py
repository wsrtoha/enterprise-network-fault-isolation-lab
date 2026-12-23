"""S5 and S6: documents, diagram, examples and version agree with the code, and the workflow keeps its limits."""
import ast
import json
import re
import unittest

from support import ORDER, ROOT, isolate, run_cli


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class Documents(unittest.TestCase):
    def test_the_readme_diagram_is_the_component_file(self):
        blocks = re.findall(r"```mermaid\n(.*?)```", read("README.md"), re.S)
        self.assertEqual(blocks, [read("architecture/components.mmd")])

    def test_the_diagram_edges_are_the_direct_dependencies(self):
        edges = set()
        for line in read("architecture/components.mmd").splitlines()[1:]:
            names = line.split(" --> ")
            edges |= {(one.strip(), two.strip()) for one, two in zip(names, names[1:])}
        self.assertEqual(edges, {(parent, check) for check in ORDER for parent in isolate.DEPENDS[check]})

    def test_the_quick_start_output_and_the_exit_codes_named_beside_it(self):
        expected = {"dns-and-mtu": 1, "clear": 0, "several-paths": 1}
        self.assertEqual({p.stem for p in (ROOT / "examples").iterdir()}, set(expected))
        for name, code in expected.items():
            got = run_cli((ROOT / "examples" / (name + ".json")).read_bytes())
            self.assertEqual((got[0], got[2]), (code, b""))
            if name == "dns-and-mtu":
                self.assertIn("```\n" + got[1].decode("ascii") + "```", read("README.md"))
            if name == "several-paths":
                self.assertEqual(len({p["decision"] for p in json.loads(got[1])["paths"]}), 3)

    def test_the_version_is_the_same_everywhere(self):
        self.assertEqual(isolate.VERSION, "0.1.0")
        self.assertIn("Version 0.1.0.", read("README.md"))
        self.assertIn("version 0.1.0", read("docs/known-limitations.md"))

    def test_the_policy_table_matches_the_dependencies(self):
        rows = re.findall(r"^\| ([A-Z]+) \| ([^|]+) \| ([^|]+) \|", read("docs/diagnosis-policy.md"), re.M)
        self.assertEqual(tuple(row[0] for row in rows), ORDER)
        for check, direct, above in rows:
            self.assertEqual(direct, ", ".join(isolate.DEPENDS[check]) or "none")
            self.assertEqual(above, ", ".join(c for c in ORDER if c in isolate.ANCESTORS[check]) or "none")

    def test_relative_links_and_the_requirements_map_resolve(self):
        for path in [ROOT / "README.md", ROOT / "SECURITY.md", *(ROOT / "docs").glob("*.md")]:
            for link in re.findall(r"\]\(([^)#]+)\)", path.read_text(encoding="utf-8")):
                self.assertTrue((path.parent / link).is_file(), (path.name, link))
        defined = set()
        for path in (ROOT / "tests").glob("test_*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            defined |= {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}
        text = read("docs/requirements-to-tests.md")
        self.assertEqual(set(re.findall(r"`(test_\w+)`", text)), defined)
        self.assertIn("%d test methods" % len(defined), text)

    def test_the_workflow_is_read_only_and_pinned(self):
        text = read(".github/workflows/ci.yml")
        self.assertIn("permissions:\n  contents: read\n", text)
        self.assertNotIn("write", re.sub(r"#.*", "", text))
        uses = re.findall(r"uses: (\S+)", text)
        self.assertEqual(len(uses), 7)
        for action in uses:
            self.assertRegex(action, r"^actions/[a-z-]+@[0-9a-f]{40}$")
        self.assertEqual(text.count("persist-credentials: false"), text.count("actions/checkout@"))
        for line in ('diff -u demo/results/results.json "${{ runner.temp }}/demo-results/results.json"',
                     'diff -u demo/results/summary.md "${{ runner.temp }}/demo-results/summary.md"',
                     "sha256sum results.json summary.md provenance.txt > SHA256SUMS.txt",
                     "python3 tests/credential_gate.py --self-test", "python3 tests/credential_gate.py --unfiltered",
                     'for mode in "" "--unfiltered"; do', "run: python tests/privacy_scan.py --self-test"):
            self.assertIn(line, text)


if __name__ == "__main__":
    unittest.main()
