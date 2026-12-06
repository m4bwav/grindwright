"""Tests for grw.py wait-answers and the driver's answer-wait allowance. A fake ask.py stands in for askwright."""
import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

os.environ.setdefault("GRINDWRIGHT_REPORT", "off")  # tests never open a browser
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
import grind_loop  # noqa: E402
import grw  # noqa: E402
from test_grw import Base  # noqa: E402

FAKE_ASK = r'''
import json, os, sys, time, pathlib
args = sys.argv[1:]
s = pathlib.Path(args[1])
cfg = json.loads((s / "fake.json").read_text()) if (s / "fake.json").exists() else {}
with open(s.parent / "calls.log", "a") as f:
    f.write(" ".join([s.name] + args[2:]) + "\n")
if "--wait-done" in args:
    (s / "pid").write_text(str(os.getpid()))
    end = time.time() + cfg.get("delay", 0)
    while time.time() < end:
        time.sleep(0.05)
    if cfg.get("done"):
        (s / "waited").write_text("x")
        print(json.dumps({"ok": True, "done": True, "answered": ["q1"], "open": 1, "timed_out": False,
                          "claim": cfg.get("claim", {"claimed": True, "mark": 1})}))
    else:
        if cfg.get("survive"):
            (s / "survived").write_text("x")
        print(json.dumps({"ok": True, "done": False, "answered": [], "open": 1, "timed_out": True}))
else:
    done = (s / "waited").exists() or cfg.get("already")
    print(json.dumps({"ok": True, "done": bool(done), "answered": ["q1"] if done else [], "open": 1}))
'''


class AnswerWait(Base):
    def setUp(self):
        super().setUp()
        self.profile({"discover": []})
        self.root = Path(self.dir.name)
        fake = self.root / "ask.py"
        fake.write_text(FAKE_ASK, encoding="utf-8")
        os.environ["GRINDWRIGHT_ASK"] = str(fake)
        self.sets = self.root / "sets"
        self.sets.mkdir()

    def waiting(self, name, **fake):
        folder = self.sets / name
        folder.mkdir()
        (folder / "fake.json").write_text(json.dumps(fake), encoding="utf-8")
        made = self.grw("add", "ask " + name, "--lane", "code", "--source", "t", "--value", "4", "--human-min", "5", "--person", "alex")["id"]
        self.grw("set", made, "state=waiting-on-human", f"set={folder.as_posix()}")
        return made

    def waits_started(self):
        log = self.sets / "calls.log"
        return [line for line in log.read_text().splitlines() if "--wait-done" in line] if log.exists() else []

    def test_waits_with_claim_and_keeps_the_deadline_across_calls(self):
        self.waiting("a")
        self.assertIn("wait-answers", " ".join(self.grw("session", "check", "--no-probe")["why"]))
        first = self.grw("wait-answers", "--no-probe")
        self.assertEqual((first["waited"], first["answered"], first["minutes_left"]), (True, False, 120))
        self.assertIn("again", first["next"])
        self.assertIn("a --wait-done --timeout 540 --claim", self.waits_started()[0])
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-03T13:50:00"
        second = self.grw("wait-answers", "--no-probe")
        self.assertEqual(second["minutes_left"], 10)
        self.assertIn("--timeout 540 ", self.waits_started()[1])
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-03T13:56:00"
        self.grw("wait-answers", "--no-probe")
        self.assertIn("--timeout 240 ", self.waits_started()[2])  # the last call waits only what is left
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-03T14:01:00"
        spent = self.grw("wait-answers", "--no-probe")
        self.assertEqual((spent["waited"], spent["minutes_left"]), (False, 0))
        self.assertIn("spent", spent["next"])
        self.assertEqual(len(self.waits_started()), 3)
        self.assertNotIn("wait-answers", " ".join(self.grw("session", "check", "--no-probe")["why"]))

    def test_a_new_session_gets_a_new_deadline(self):
        self.waiting("a")
        self.grw("wait-answers", "--no-probe")
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-03T13:00:00"
        self.grw("session", "start", "--no-probe")
        self.assertEqual(self.grw("wait-answers", "--no-probe")["minutes_left"], 120)

    def test_profile_minutes_zero_turns_it_off_and_the_option_overrides(self):
        self.waiting("a")
        self.profile({"discover": [], "answer_wait_minutes": 0})
        off = self.grw("wait-answers", "--no-probe")
        self.assertFalse(off["waited"])
        self.assertIn("answer_wait_minutes is 0", off["why"])
        self.assertEqual(self.waits_started(), [])
        self.assertNotIn("wait-answers", " ".join(self.grw("session", "check", "--no-probe")["why"]))
        self.assertEqual(self.grw("wait-answers", "--no-probe", "--minutes", "5")["minutes_left"], 5)
        self.profile({"discover": [], "answer_wait_minutes": 12})
        self.grw("session", "start", "--no-probe")
        self.assertEqual(self.grw("wait-answers", "--no-probe")["minutes_left"], 12)
        self.profile({"discover": [], "answer_wait_minutes": 5000})  # never more than 24 hours
        self.grw("session", "start", "--no-probe")
        self.assertEqual(self.grw("wait-answers", "--no-probe")["minutes_left"], 1440)

    def test_refused_while_work_is_selectable(self):
        self.waiting("a")
        self.add("real work", 4)
        refused = self.grw("wait-answers", "--no-probe", expect=2)
        self.assertIn("selectable", refused["refused"][0])
        self.assertEqual(self.waits_started(), [])

    def test_nothing_on_a_set_means_no_wait(self):
        made = self.add("review", 4, 5, "code", "--person", "alex")
        self.grw("set", made, "state=waiting-on-human", "pr=7")
        answer = self.grw("wait-answers", "--no-probe")
        self.assertFalse(answer["waited"])
        self.assertIn("askwright set", answer["why"])

    def test_claimed_answers_sync_and_send_the_session_back_to_next(self):
        made = self.waiting("a", done=True)
        answer = self.grw("wait-answers", "--no-probe")
        self.assertEqual((answer["answered"], answer["claimed"], answer["id"]), (True, True, made))
        self.assertEqual(answer["sync"]["answers"][0]["id"], made)
        self.assertIn("step 2", answer["next"])
        self.assertEqual(self.grw("next", "--no-probe")["next"]["action"], "act-on-answers")
        self.assertNotIn("answer_wait", json.loads((self.state / "session.json").read_text(encoding="utf-8")) if (self.state / "session.json").exists() else {})

    def test_refused_claim_stops_as_before(self):
        made = self.waiting("a", done=True, claim={"claimed": False, "reason": "person-continues"})
        answer = self.grw("wait-answers", "--no-probe")
        self.assertEqual((answer["answered"], answer["claimed"], answer["claim"]), (True, False, "person-continues"))
        self.assertIn("stop as before", answer["next"])
        self.assertEqual(self.grw("show", made)["item"]["state"], "waiting-on-human")
        self.assertNotIn("wait-answers", " ".join(self.grw("session", "check", "--no-probe")["why"]))

    def test_first_answer_wins_and_the_other_waiters_are_stopped(self):
        self.waiting("a", done=True, delay=0.3)
        self.waiting("b", delay=2.5, survive=True)
        began = time.monotonic()
        answer = self.grw("wait-answers", "--no-probe")
        self.assertLess(time.monotonic() - began, 2.5)
        self.assertTrue(answer["claimed"])
        self.assertEqual(answer["set"], (self.sets / "a").as_posix())
        stopped = answer["stopped_waiters"]
        self.assertEqual([s["set"] for s in stopped], [(self.sets / "b").as_posix()])
        self.assertEqual(stopped[0]["pid"], int((self.sets / "b" / "pid").read_text()))
        time.sleep(3)
        self.assertFalse((self.sets / "b" / "survived").exists())

    def test_a_set_already_done_is_not_waited_on(self):
        made = self.waiting("a", already=True)
        answer = self.grw("wait-answers", "--no-probe")
        self.assertFalse(answer["waited"])
        self.assertEqual(answer["already_done"], [made])
        self.assertEqual(self.waits_started(), [])
        self.assertIn("step 2", answer["next"])

    def test_the_state_is_not_locked_during_the_wait(self):
        self.waiting("a", delay=1.5)
        script = Path(grw.__file__)
        child = subprocess.Popen([sys.executable, str(script), "--state", str(self.state), "wait-answers", "--no-probe"],
                                 stdout=subprocess.PIPE)
        deadline = time.monotonic() + 5
        while not (self.sets / "a" / "pid").exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertFalse((self.state / ".lock").exists())
        self.add("written meanwhile", 2)
        out, _ = child.communicate(timeout=30)
        self.assertTrue(json.loads(out)["waited"])


class DriverAllowance(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.state = Path(self.dir.name) / "grind"
        os.environ["GRINDWRIGHT_PLUGIN_DIRS"] = str(Path(self.dir.name) / "none")
        self.addCleanup(os.environ.pop, "GRINDWRIGHT_PLUGIN_DIRS", None)
        with contextlib.redirect_stdout(io.StringIO()):
            grw.main(["--state", str(self.state), "init", "--project", "T", "--repo", self.dir.name])
            grw.main(["--state", str(self.state), "add", "work", "--lane", "code", "--source", "t", "--value", "4"])

    def allowed(self, extra):
        path = self.state / "profile.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text(encoding="utf-8")), **extra)), encoding="utf-8")
        seen = []

        def fake_session(command, cwd, timeout, env=None):
            seen.append(timeout)
            raise subprocess.TimeoutExpired(command, timeout)
        real, grind_loop.session = grind_loop.session, fake_session
        self.addCleanup(setattr, grind_loop, "session", real)
        with contextlib.redirect_stdout(io.StringIO()):
            grind_loop.main(["p.md", "--state", str(self.state), "--max-sessions", "1", "--max-hours", "30",
                             "--session-minutes", "10", "--no-report", "--go", "--", sys.executable])
        return seen[0]

    def test_session_limit_grows_by_the_answer_wait(self):
        self.assertEqual(self.allowed({}), (10 + 120) * 60)  # 2 hours by default
        self.assertEqual(self.allowed({"answer_wait_minutes": 0}), 10 * 60)
        self.assertEqual(self.allowed({"answer_wait_minutes": 15}), 25 * 60)
        self.assertEqual(self.allowed({"answer_wait_minutes": 5000}), (10 + 1440) * 60)


if __name__ == "__main__":
    unittest.main()
