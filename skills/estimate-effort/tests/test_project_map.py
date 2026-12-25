"""Check project inventory on small synthetic repositories."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "project_map.py"


class TestProjectMap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_map(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.root), *args],
            capture_output=True, text=True, encoding="utf-8",
        )

    def test_full_inventory_limited_samples_and_evidence(self):
        self.write("Shop.slnx", '<Solution><Project Path="Orders/Orders.csproj"/></Solution>')
        self.write("Orders/Orders.csproj", '<ProjectReference Include="Contracts.csproj"/>')
        self.write("Orders/App.cs", '// Route\napp.MapGet("/orders", GetOrders);')
        self.write("Orders/Store.cs", "class Store : DbContext { }")
        self.write("Orders/Migrations/StoreModelSnapshot.cs", "class StoreModelSnapshot : ModelSnapshot { }")
        self.write("docs/adr.md", "Proposed design")
        self.write("Orders/openapi.yaml", "openapi: 3.0.0")
        self.write("Jobs/go.mod", "module example/jobs")
        self.write("Jobs/consumer.go", "reader.ReadMessage(ctx)")
        self.write("Jobs/consumer_test.go", "func TestRead() {}")
        self.write("Search/pom.xml", "<project/>")
        self.write("Search/Consumer.java", "@KafkaListener public void handle() {}")
        self.write("Search/Stats.java", "MeterRegistry registry;")
        self.write("Web/package.json", "{}")
        self.write("Web/Dockerfile", "FROM example")
        result = self.run_map("--limit", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["files_seen"], 15)
        self.assertCountEqual(report["manifests"], [
            "Shop.slnx", "Jobs/go.mod", "Orders/Orders.csproj", "Search/pom.xml", "Web/package.json",
        ])
        signals = report["signals"]
        self.assertEqual(signals["events"]["files"], 2)
        self.assertEqual(len(signals["events"]["samples"]), 1)
        self.assertEqual(signals["http_rpc"]["samples"], ["Orders/App.cs:2"])
        self.assertEqual(signals["module_links"]["files"], 2)
        for group in ("metrics", "delivery", "module_links", "docs", "contracts", "tests",
                      "db_scripts", "data_access", "model_migrations"):
            self.assertIn(group, signals)

    def test_inventory_does_not_execute_or_print_code(self):
        marker = self.root / "executed"
        self.write("app.py", f"open({str(marker)!r}, 'w').close()\n# Histogram private-value")
        self.write(".env.py", "KafkaListener")
        self.write("node_modules/tool/index.ts", "KafkaListener")
        self.write("build/go.mod", "module generated")
        self.write("too_big.cs", "KafkaListener" + " " * 1024**2)
        self.write("invalid.py", "").write_bytes(b"\xff\xfe")
        result = self.run_map()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(marker.exists())
        self.assertNotIn("private-value", result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["content_scanned"], 1)
        self.assertEqual(report["manifests"], [])
        self.assertNotIn("events", report["signals"])
        self.assertEqual(report["skipped"], {
            "excluded_dirs": 2, "excluded_files": 1, "oversized": 1, "unreadable_files": 1,
        })

    def test_no_symlinks_or_directory_cycles(self):
        target = self.write("vendor/foo.go", "outbox")
        try:
            (self.root / "link.go").symlink_to(target)
            (self.root / "nested").symlink_to(self.root, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("Symlinks not supported")
        data = json.loads(self.run_map().stdout)
        self.assertEqual(data["signals"], {})
        self.assertEqual(data["content_scanned"], 0)

    def test_invalid_limit_and_missing_root(self):
        self.assertEqual(self.run_map("--limit", "0").returncode, 2)
        self.root = self.root / "missing"
        self.assertEqual(self.run_map().returncode, 2)


if __name__ == "__main__":
    unittest.main()
