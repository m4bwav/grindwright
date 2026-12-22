# harvestwright: ishandutta2007-awesome-agent-orchestration-platforms https://github.com/ishandutta2007/Awesome-Agent-Orchestration-Platforms tier - 2026-12-22 (wind-down before a hard stop, idea from the design notes of its fractal entry https://github.com/plasma-ai/fractal, Apache-2.0, written fresh)
"""grind_loop tells every session when it will be killed and when to start landing its work."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_grind_loop  # noqa: E402

grind_loop = test_grind_loop.grind_loop
STAMP = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}")


class WindDown(unittest.TestCase):
    setUp, grw, fake, go, no_answer_wait = (getattr(test_grind_loop.Loop, name) for name in ("setUp", "grw", "fake", "go", "no_answer_wait"))

    def prompts(self, *more):
        log = self.root / "prompts.log"
        self.go(self.fake(f"import sys; open({str(log)!r}, 'a').write(sys.argv[-1].replace(chr(10), ' ') + chr(10))"), *more)
        return log.read_text(encoding="utf-8").splitlines()

    def times(self, prompt):
        """(killed, told at, land by) as seconds."""
        return [datetime.strptime(t, "%Y-%m-%d %H:%M:%S %z").timestamp() for t in STAMP.findall(prompt)]

    def test_every_session_hears_its_limit(self):
        self.no_answer_wait()
        found = self.prompts("--session-minutes", "30")
        self.assertEqual(len(found), 2)  # the second idle session stops the run
        for prompt in found:
            killed, now, land = self.times(prompt)
            self.assertRegex(prompt, r"^Execute \S*p\.md TIME LIMIT:")
            self.assertAlmostEqual(killed - now, 1800, delta=2)
            self.assertAlmostEqual(killed - land, 180, delta=2)

    def test_the_answer_wait_moves_the_limit(self):
        killed, now, _ = self.times(self.prompts("--session-minutes", "10", "--max-hours", "5")[0])
        self.assertAlmostEqual(killed - now, (10 + 120) * 60, delta=5)  # the profile's default wait is 2 hours

    def test_the_gap_can_be_set_or_turned_off(self):
        killed, _, land = self.times(self.prompts("--wind-down", "7.5")[0])
        self.assertAlmostEqual(killed - land, 450, delta=2)
        (self.root / "prompts.log").unlink()
        self.assertNotIn("TIME LIMIT", self.prompts("--wind-down", "0")[0])

    def test_the_gap_has_a_floor_a_ceiling_and_never_passes_half(self):
        for allowed, gap in ((600, 120), (3600, 360), (8 * 3600, 900), (60, 30), (0, 0)):
            with self.subTest(allowed=allowed):
                self.assertEqual(grind_loop.wind_down_seconds(allowed), gap)
        self.assertEqual(grind_loop.wind_down_seconds(600, 60), 300)

    def test_the_times_stay_in_order_when_the_clocks_go_back(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import grind_loop; from datetime import datetime, timezone; "
                "print(grind_loop.time_limit(1800, None, datetime(2027, 11, 7, 6, 45, tzinfo=timezone.utc).timestamp()))")
        zone = "CST6CDT" if sys.platform == "win32" else "CST6CDT,M3.2.0,M11.1.0"  # Windows knows no rules; a bare name may have no zone file
        done = subprocess.run([sys.executable, "-c", code, str(Path(grind_loop.__file__).parent)], capture_output=True, text=True,
                              env=dict(os.environ, TZ=zone))
        self.assertEqual(STAMP.findall(done.stdout), ["2027-11-07 01:15:00 -0600", "2027-11-07 01:45:00 -0500", "2027-11-07 01:12:00 -0600"], done.stderr)

    @unittest.skipUnless(sys.platform == "win32", "cmd.exe wrappers are a Windows matter")
    def test_a_cmd_wrapper_passes_the_whole_text_on(self):
        (self.root / "show.py").write_text("import json, sys; open(sys.argv[1], 'w').write(json.dumps(sys.argv[2:]))", encoding="utf-8")
        (self.root / "agent.cmd").write_text(f'@"{sys.executable}" "{self.root / "show.py"}" "{self.root / "got.json"}" %*\n', encoding="utf-8")
        sent = "Execute p.md" + grind_loop.time_limit(1800, None, 1.8e9)
        subprocess.run([str(self.root / "agent.cmd"), sent], check=True)
        self.assertEqual(json.loads((self.root / "got.json").read_text(encoding="utf-8")), [sent])

    def test_bad_minutes_are_refused(self):
        for bad in ("-1", "nan", "inf"):
            with self.subTest(minutes=bad), contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit):
                    grind_loop.main(["p.md", "--max-sessions", "1", "--max-hours", "1", "--wind-down", bad])
                self.assertIn("--wind-down takes minutes", err.getvalue())


if __name__ == "__main__":
    unittest.main()
