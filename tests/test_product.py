"""Tests for the product tracks: grw.py product-scan and product-due."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_grw import Base  # noqa: E402
import grw  # noqa: E402
import grw_product  # noqa: E402


class Product(Base):
    def setUp(self):
        super().setUp()
        repo = Path(self.dir.name)
        (repo / "package.json").write_text(json.dumps({"devDependencies": {"jest": "29"}}), encoding="utf-8")
        for page in ("pages/index.tsx", "pages/pricing.tsx", "pages/checkout.tsx", "pages/_app.tsx"):
            (repo / page).parent.mkdir(exist_ok=True)
            (repo / page).write_text("x", encoding="utf-8")
        (repo / "e2e").mkdir()
        (repo / "e2e" / "buy.spec.ts").write_text("await page.goto('/checkout')", encoding="utf-8")
        self.calls = []
        real = grw_product.run_cmd

        def fake(argv, cwd, timeout=180):
            self.calls.append(argv)
            joined = " ".join(argv) if isinstance(argv, list) else argv
            if "outdated" in joined:
                return 1, json.dumps({"react": {"current": "17.0.2", "wanted": "17.0.2", "latest": "19.1.0"},
                                      "lodash": {"current": "4.17.20", "latest": "4.17.21"}}), ""
            if "audit" in joined:
                return 1, json.dumps({"vulnerabilities": {"minimist": {"severity": "high"}}}), ""
            if " ls " in f" {joined} ":
                return 0, json.dumps({"dependencies": {"request": {"version": "2.88.2"}, "react": {"version": "17.0.2"}}}), ""
            if "view request@" in joined:
                return 0, "request has been deprecated\n", ""
            if joined == "build":
                return 0, "warn: punycode module is deprecated\nok\n", ""
            return 0, "", ""
        grw_product.run_cmd = fake
        self.addCleanup(setattr, grw_product, "run_cmd", real)
        self.profile({"product": {"deprecation_cmds": ["build"]}})

    def test_deps_ranks_major_and_audit(self):
        new = self.grw("product-scan", "--track", "deps")["tracks"]["deps"]["new"]
        titles = [f["title"] for f in new]
        self.assertEqual(new[0]["value"], 4)
        self.assertIn("Update react 17.0.2 to 19.1.0 (major)", titles)
        self.assertTrue(any("lodash" in t and "patch" in t for t in titles))

    def test_tests_track_finds_untested_route_and_missing_approval(self):
        out = self.grw("product-scan", "--track", "tests")["tracks"]["tests"]
        keys = {f["key"] for f in out["new"]}
        self.assertIn("route:pricing", keys)
        self.assertNotIn("route:checkout", keys)
        self.assertNotIn("route:_app", keys)
        self.assertIn("no-approval", keys)
        self.assertNotIn("no-e2e", keys)

    def test_deprecations_package_and_warning(self):
        out = self.grw("product-scan", "--track", "deprecations")["tracks"]["deprecations"]["new"]
        titles = " ".join(f["title"] for f in out)
        self.assertIn("request@2.88.2", titles)
        self.assertIn("punycode", titles)

    def test_added_or_skipped_findings_drop_out(self):
        first = self.grw("product-scan", "--track", "tests")["tracks"]["tests"]["new"]
        pick = next(f for f in first if f["key"] == "route:pricing")
        self.grw("add", pick["title"], "--lane", "code", "--source", f"product:{pick['key']}", "--value", "3")
        self.grw("skip", "product:no-approval", "--why", "not worth it")
        again = {f["key"] for f in self.grw("product-scan", "--track", "tests")["tracks"]["tests"]["new"]}
        self.assertNotIn("route:pricing", again)
        self.assertNotIn("no-approval", again)

    def test_due_follows_schedule(self):
        self.assertIn("deps", self.grw("product-due")["due"])
        self.grw("product-scan", "--track", "deps")
        due = self.grw("product-due")
        self.assertNotIn("deps", due["due"])
        self.assertIn("tests", due["due"])

    def test_npm_without_an_answer_is_a_problem(self):
        """npm reports its own failure as JSON too (npm 11.16 without its registry, exit code 1); that read as "nothing found"."""
        def fake(argv, cwd, timeout=180):
            if argv[1] == "outdated":
                return 1, json.dumps({"error": {"code": "ECONNREFUSED", "summary": "FetchError: request to http://127.0.0.1:9/react failed", "detail": ""}}), ""
            if argv[1] == "audit":
                return 1, json.dumps({"message": "request to http://127.0.0.1:9/-/npm/v1 failed", "error": {"summary": "", "detail": ""}}), ""
            if argv[1] == "ls":  # this one is an answer: a package is missing, the rest is listed
                return 1, json.dumps({"error": {"code": "ELSPROBLEMS", "summary": "missing: x@1"}, "problems": ["missing: x@1"],
                                      "dependencies": {"request": {"version": "2.88.2"}, "react": {"version": "17.0.2"}, "x": {"missing": True}}}), ""
            return 1, "", "npm error code ECONNREFUSED"
        grw_product.run_cmd = fake
        tracks = self.grw("product-scan")["tracks"]
        self.assertEqual(tracks["deps"]["problems"], ["npm outdated failed: FetchError: request to http://127.0.0.1:9/react failed",
                                                      "npm audit failed: request to http://127.0.0.1:9/-/npm/v1 failed"])
        self.assertEqual(tracks["deprecations"]["problems"], ["npm view gave no answer for react@17.0.2, request@2.88.2"])

    def test_a_command_that_gave_nothing_is_named(self):
        """Not found, or ended at its time limit: that is a problem to report, not "no findings", and its error text is no warning."""
        self.profile({"product": {"deprecation_cmds": ["npm run find-deprecated"]}})
        grw_product.run_cmd = lambda argv, cwd, timeout=180: (127, "", f"Command '{argv}' timed out after {timeout} seconds")
        tracks = self.grw("product-scan")["tracks"]
        self.assertEqual(tracks["deprecations"]["new"], [])
        self.assertIn("npm run find-deprecated: Command 'npm run find-deprecated' timed out after 900 seconds", tracks["deprecations"]["problems"])
        for name, track in (("ls", "deprecations"), ("outdated", "deps"), ("audit", "deps")):
            self.assertTrue([p for p in tracks[track]["problems"] if p.startswith(f"npm {name} failed")], (name, tracks[track]["problems"]))


class TimeLimits(Base):
    """At a time limit the program behind the shell, npm or a .cmd file ends too; on Windows the call used to wait for that program."""
    def setUp(self):
        super().setUp()
        folder = Path(self.dir.name)
        self.dots = folder / "dots"
        (folder / "beat.py").write_text("import sys, time\nfor _ in range(200):\n    with open(sys.argv[1], 'a') as f: f.write('.')\n    time.sleep(0.1)\n", encoding="utf-8")
        self.line = subprocess.list2cmdline([sys.executable, str(folder / "beat.py"), str(self.dots)])  # adds a dot ten times a second for 20 s

    def ends_in_time(self, call):
        t = time.time()
        got = call()
        self.assertLess(time.time() - t, 12)
        size = self.dots.stat().st_size
        time.sleep(0.6)
        self.assertEqual(self.dots.stat().st_size, size, "the program goes on")
        return got

    def test_project_command(self):
        code, out, err = self.ends_in_time(lambda: grw_product.run_cmd(self.line, self.dir.name, timeout=2))
        self.assertEqual((code, out), (127, ""))
        self.assertIn("timed out after 2 seconds", err)

    def test_npm(self):
        npm = Path(self.dir.name) / ("npm.cmd" if os.name == "nt" else "npm")
        npm.write_text(f"@{self.line}\n" if os.name == "nt" else f"#!/bin/sh\n{self.line}\n", encoding="utf-8")
        npm.chmod(0o755)
        self.assertEqual(self.ends_in_time(lambda: grw_product.run_cmd([str(npm), "audit", "--json"], self.dir.name, timeout=2))[0], 127)

    def test_token_meter(self):
        self.profile({"meter": self.line})
        with mock.patch.object(grw, "METER_SECONDS", 2, create=True):
            self.ends_in_time(lambda: self.add("Fix the jump"))
        self.assertNotIn("mark", (self.state / "events.jsonl").read_text(encoding="utf-8"))
