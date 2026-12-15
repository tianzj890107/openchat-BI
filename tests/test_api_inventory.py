"""Check upstream originals and the route review list without starting the service."""

import ast
import hashlib
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "API"
SOURCES = {
    "web/app.py": "",
    "web/mcp_endpoint.py": "",
    "cockpit/router.py": "/api/cockpit",
    "cockpit/component_results.py": "/api/cockpit",
    "rule_engine/router.py": "/api/rule-engine",
}


def declared_routes():
    for filename, prefix in SOURCES.items():
        source = ROOT / "bi_agent" / filename
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                    continue
                method = decorator.func.attr.upper()
                if method in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}:
                    yield method, prefix + ast.literal_eval(decorator.args[0]), filename


class ApiInventoryTests(unittest.TestCase):
    def test_upstream_files(self):
        received = API / "received"
        sources = {p.name for p in received.iterdir() if p.is_dir() and not p.name.startswith(".")}
        self.assertTrue({"iam", "ontology", "fuxi", "x360"} <= sources)
        for source in sorted(sources):
            with self.subTest(source=source):
                directory = received / source
                manifest = (directory / "MANIFEST.md").read_text(encoding="utf-8")
                entries = re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", manifest, re.M)
                files = {}
                for path in directory.rglob("*"):
                    relative = path.relative_to(directory)
                    if not path.is_file() or relative.parts[0] == "notes" or path.name == ".DS_Store":
                        continue
                    if relative.as_posix() != "MANIFEST.md":
                        files[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertTrue(entries)
                self.assertCountEqual(entries, files.items())

    def test_index_links(self):
        for name in ["README.md", "provided/cockpit-component-results.md", "internal/iam-integration.md"]:
            document = API / name
            for link in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    self.assertTrue((document.parent / link.strip("<>").split("#")[0]).is_file(), link)

    def test_route_inventory(self):
        inventory = (API / "internal/analytics-routes.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| ([A-Z]+) \| `([^`]+)` \| `([^`]+)` \|$", inventory, re.M)
        self.assertCountEqual(rows, declared_routes())
