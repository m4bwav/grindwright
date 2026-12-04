"""Two computers, two state folders, one repository host: claims made through host refs. gh is faked."""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crew import Base  # noqa: E402

import grw_work  # noqa: E402


class FakeHost:
    """Just enough of the git refs API: creating an existing ref fails with 422, a non-fast-forward PATCH too."""

    def __init__(self):
        self.refs, self.commits, self.calls, self.n = {}, {"base": {"tree": {"sha": "t0"}, "message": "", "parents": []}}, [], 0
        self.pulls = []

    def run(self, *argv, stdin=None):
        self.calls.append(argv)
        if argv[0] != "api":
            return ""
        method, path = argv[2], argv[3]
        body = json.loads(stdin) if stdin else None
        tail = path.split("/git/", 1)[-1] if "/git/" in path else path
        if method == "GET" and path == "repos/o/r":
            return json.dumps({"default_branch": "main"})
        if method == "GET" and path.endswith("/commits/main"):
            return json.dumps({"sha": "base", "commit": {"tree": {"sha": "t0"}}})
        if method == "POST" and tail == "commits":
            self.n += 1
            sha = f"c{self.n}"
            self.commits[sha] = {"tree": {"sha": body["tree"]}, "message": body["message"], "parents": body["parents"]}
            return json.dumps({"sha": sha})
        if method == "GET" and tail.startswith("commits/"):
            return json.dumps(self.commits[tail.split("/", 1)[1]])
        if method == "GET" and path.startswith("repos/o/r/pulls?state=open"):
            return json.dumps(self.pulls if path.endswith("page=1") else [])
        if method == "POST" and tail == "refs":
            name = body["ref"][len("refs/"):]
            if name in self.refs:
                raise grw_work.Refused(["gh api failed: Reference already exists (HTTP 422)"])
            self.refs[name] = body["sha"]
            return json.dumps({"ref": body["ref"]})
        if tail.startswith("ref/") or tail.startswith("refs/"):
            name = tail.split("/", 1)[1]
            if name not in self.refs:
                raise grw_work.Refused(["gh api failed: Not Found (HTTP 404)"])
            if method == "GET":
                return json.dumps({"object": {"sha": self.refs[name]}})
            if method == "DELETE":
                del self.refs[name]
                return ""
            if method == "PATCH":
                if self.refs[name] not in self.commits[body["sha"]]["parents"]:
                    raise grw_work.Refused(["gh api failed: Update is not a fast forward (HTTP 422)"])
                self.refs[name] = body["sha"]
                return "{}"
        if method == "GET" and tail.startswith("matching-refs/"):
            prefix = tail.split("/", 1)[1]
            return json.dumps([{"ref": "refs/" + k, "object": {"sha": v}} for k, v in self.refs.items() if k.startswith(prefix)])
        raise AssertionError(f"unexpected call {argv}")


class TwoComputers(Base):
    profile_extra = {"work": {"remote": {"repo": "o/r", "lease_hours": 6}}}

    def setUp(self):
        super().setUp()
        self.host = FakeHost()
        saved = {n: getattr(grw_work, n) for n in ("gh", "gh_json")}
        self.addCleanup(lambda: [setattr(grw_work, n, f) for n, f in saved.items()])
        grw_work.gh = self.host.run
        grw_work.gh_json = lambda *a: json.loads(self.host.run("api", "-X", "GET", *a) or "[]")
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-08T12:00:00"
        self.addCleanup(os.environ.pop, "GRINDWRIGHT_NOW", None)
        self.addCleanup(os.environ.pop, "GRINDWRIGHT_MACHINE", None)
        # the second computer: its own state folder, same project, same host
        self.home = self.state
        self.title = "alpha engine rewrite"
        self.mine = self.add(self.title)
        self.state = self.root / "grind-b"
        self.run_grw("init", "--project", "T", "--repo", str(self.root))
        for name in ("profile.json", "road.json"):
            (self.state / name).write_text((self.home / name).read_text(encoding="utf-8"), encoding="utf-8")
        self.theirs = self.add(self.title)
        self.away = self.state
        self.state = self.home

    def on(self, computer, *argv):
        os.environ["GRINDWRIGHT_MACHINE"] = computer
        self.state = self.home if computer == "pc-a" else self.away
        return self.run_grw(*argv)

    def test_second_computer_is_refused_and_skips_it(self):
        code, got = self.on("pc-a", "claim", self.mine)
        self.assertEqual(code, 0, got)
        self.assertEqual(got["remote"]["machine"], "pc-a")
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertNotEqual(code, 0)
        self.assertIn("pc-a", json.dumps(got))
        _, nxt = self.on("pc-b", "next", "--no-probe")
        self.assertIn("another computer is on it", json.dumps(nxt))

    def test_sync_marks_the_item_and_done_releases_it(self):
        self.on("pc-a", "claim", self.mine)
        _, synced = self.on("pc-b", "sync")
        self.assertEqual(synced["remote"]["others"][0]["machine"], "pc-a")
        self.on("pc-a", "done", self.mine, "--evidence", "tests pass", "--oracle", "tests")
        self.assertEqual(self.host.refs, {})
        _, synced = self.on("pc-b", "sync")
        self.assertEqual(synced["remote"]["others"], [])
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertEqual(code, 0, got)

    def test_expired_claim_is_taken_over_with_a_fast_forward(self):
        self.on("pc-a", "claim", self.mine)
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-08T19:00:00"
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertEqual(code, 0, got)
        self.assertEqual(got["remote"]["took_over"]["machine"], "pc-a")
        sha = self.host.refs[self.key()]
        self.assertIn('"machine": "pc-b"', self.host.commits[sha]["message"])

    def key(self, legacy=False):
        return ("heads/grind-claim/" if legacy else "grindwright/claims/") + "t-" + grw_work.key_of(self.title)

    def plant_legacy(self, machine, until):
        self.host.n += 1
        sha = f"c{self.host.n}"
        holder = {"machine": machine, "session": "solo", "item": "gold", "title": self.title, "at": "2026-11-08T06:00:00", "until": until}
        self.host.commits[sha] = {"tree": {"sha": "t0"}, "message": "grindwright claim\n\n" + json.dumps(holder), "parents": ["base"]}
        self.host.refs[self.key(legacy=True)] = sha

    def test_claim_is_a_ref_outside_the_branches(self):
        self.on("pc-a", "claim", self.mine)
        self.assertEqual(list(self.host.refs), [self.key()])

    def test_any_command_that_hands_the_item_on_gives_the_claim_back(self):
        self.on("pc-a", "claim", self.mine)
        code, got = self.on("pc-a", "set", self.mine, "state=waiting-on-human")
        self.assertEqual(code, 0, got)
        self.assertEqual(self.host.refs, {})
        _, shown = self.on("pc-a", "show", self.mine)
        self.assertNotIn("remote_claim", shown["item"])

    def test_a_paused_item_keeps_its_claim(self):
        self.on("pc-a", "claim", self.mine)
        self.on("pc-a", "session", "pause", "--reason", "lunch")
        self.assertIn(self.key(), self.host.refs)

    def test_an_open_pr_keeps_other_computers_off_the_issue_in_review(self):
        for computer, item in (("pc-a", self.mine), ("pc-b", self.theirs)):
            self.on(computer, "set", item, "issue=680", "triaged=true")
        self.on("pc-a", "claim", self.mine)
        self.on("pc-a", "set", self.mine, "pr=682", "state=waiting-on-human")
        self.assertEqual(self.host.refs, {})
        self.host.pulls = [{"number": 682, "title": "Un-pinning releases the camera", "body": "Moves #680 to ready for acceptance", "html_url": "u"}]
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertNotEqual(code, 0)
        self.assertIn("PR #682", json.dumps(got))
        _, synced = self.on("pc-b", "sync")
        self.assertEqual(synced["remote"]["in_review"], [{"id": self.theirs, "pr": 682}])
        _, nxt = self.on("pc-b", "next", "--no-probe")
        self.assertIn("in review", json.dumps(nxt))
        self.host.pulls = []
        self.on("pc-b", "sync")
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertEqual(code, 0, got)

    def test_sync_sweeps_claims_whose_lease_ran_out_whoever_made_them(self):
        self.on("pc-a", "claim", self.mine)
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-08T18:30:00"
        _, synced = self.on("pc-b", "sync")
        self.assertEqual(synced["remote"]["swept"], [])
        self.assertIn(self.key(), self.host.refs)
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-08T19:30:00"
        _, synced = self.on("pc-b", "sync")
        self.assertEqual([c["machine"] for c in synced["remote"]["swept"]], ["pc-a"])
        self.assertEqual(self.host.refs, {})

    def test_a_live_legacy_branch_claim_is_honoured_and_moves_when_taken_over(self):
        self.plant_legacy("pc-a", "2026-11-08T13:00:00")
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertNotEqual(code, 0)
        self.assertIn("pc-a", json.dumps(got))
        os.environ["GRINDWRIGHT_NOW"] = "2026-11-08T13:30:00"
        code, got = self.on("pc-b", "claim", self.theirs)
        self.assertEqual(code, 0, got)
        self.assertEqual(list(self.host.refs), [self.key()])

    def test_an_expired_legacy_branch_claim_is_swept(self):
        self.plant_legacy("pc-gone", "2026-11-01T00:00:00")
        _, synced = self.on("pc-b", "sync")
        self.assertEqual([c["machine"] for c in synced["remote"]["swept"]], ["pc-gone"])
        self.assertEqual(self.host.refs, {})

    def test_remote_lists_claims_and_ticket_first_refuses_untracked(self):
        self.on("pc-a", "claim", self.mine)
        _, listed = self.on("pc-b", "remote")
        self.assertEqual([c["machine"] for c in listed["claims"]], ["pc-a"])
        profile = json.loads((self.away / "profile.json").read_text(encoding="utf-8"))
        profile["work"]["remote"]["ticket_first"] = True
        (self.away / "profile.json").write_text(json.dumps(profile), encoding="utf-8")
        other = self.add("beta shop screen")
        code, got = self.on("pc-b", "claim", other)
        self.assertIn("ticket_first", json.dumps(got))


if __name__ == "__main__":
    unittest.main()
