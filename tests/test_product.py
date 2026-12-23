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
            if isinstance(argv, str):
                return 0, "", ""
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
        self.assertIn("npm run find-deprecated failed without a deprecation warning: Command 'npm run find-deprecated' timed out after 900 seconds",
                      tracks["deprecations"]["problems"])
        for name, track in (("ls", "deprecations"), ("outdated", "deps"), ("audit", "deps")):
            self.assertTrue([p for p in tracks[track]["problems"] if p.startswith(f"npm {name} failed")], (name, tracks[track]["problems"]))

    def test_the_name_of_a_failed_command_is_no_warning_and_its_warnings_count(self):
        """cmd.exe ends with 1, not 127, when a command does not exist, so the exit code alone never named it."""
        self.profile({"product": {"deprecation_cmds": ["npm run find-deprecated"]}})
        missing = "'no-such-linter' is not recognized as an internal or external command,\noperable program or batch file.\n"
        warning = "(node:1) [DEP0005] DeprecationWarning: Buffer() is deprecated\n"
        for code, out, err, warnings, problem in (
                (1, "\n> x@1.0.0 find-deprecated\n> no-such-linter\n\n", missing, 0, "'no-such-linter' is not recognized"),
                (1, "", missing.replace("no-such-linter", "find-deprecated"), 0, "'find-deprecated' is not recognized"),
                (127, "", warning, 1, ""), (1, warning, "", 1, ""), (0, "> x@1.0.0 find-deprecated\n", "", 0, ""), (2, "", "", 0, "exit code 2")):
            with self.subTest(code=code, out=out, err=err):
                grw_product.run_cmd = lambda argv, cwd, timeout=180: (code, out, err) if isinstance(argv, str) else (0, "", "")
                track = self.grw("product-scan", "--track", "deprecations")["tracks"]["deprecations"]
                self.assertEqual((track["found"], len(track["problems"])), (warnings, 1 if problem else 0), track)
                self.assertTrue(not problem or track["problems"][0].startswith("npm run find-deprecated failed without a deprecation warning: " + problem), track)

    def test_a_workspace_is_asked_about_what_it_uses_not_about_itself(self):
        """In the folder of a workspace npm ls names the workspace, and what it uses one level down (npm 11.16)."""
        def row(name, version, resolved="", **uses):
            return {name: {"version": version, "resolved": resolved or f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz", "dependencies": uses}}
        inside = {**row("@x/a", "1.0.0", "file:../../packages/a"), **row("har-validator", "5.1.5"), **row("fork", "1.0.0", "git+ssh://git@github.com/x/fork.git#abc"),
                  **row("request", "2.88.2")}
        workspace = row("@x/b", "2.0.0", "file:../../packages/b", **inside)
        folder = Path(self.dir.name) / "packages" / "b"
        folder.mkdir(parents=True)
        (folder / "package.json").write_text('{"name": "@x/b"}', encoding="utf-8")
        asked = []

        def fake(argv, cwd, timeout=180):
            if argv[1] == "ls":
                return 0, json.dumps({"dependencies": workspace if Path(cwd) == folder else {**workspace, **row("request", "2.88.2")}}), ""
            if argv[1] == "view":
                asked.append(argv[2])
                return 0, "no longer supported\n", ""
            return 0, "", ""
        grw_product.run_cmd = fake
        track = self.grw("product-scan", "--track", "deprecations")["tracks"]["deprecations"]
        self.assertEqual((sorted(asked), track["problems"]), (["har-validator@5.1.5", "request@2.88.2"], []))
        self.assertEqual(sorted(f["title"] for f in track["new"]), ["Replace deprecated har-validator@5.1.5 in packages/b", "Replace deprecated request@2.88.2",
                                                                      "Replace deprecated request@2.88.2 in packages/b"])
        track = self.grw("product-scan", "--track", "deprecations", "--limit", "1")["tracks"]["deprecations"]
        self.assertEqual(track["problems"], ["stopped after 1 deprecated-package lookups; raise --limit"])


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
