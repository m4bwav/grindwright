"""Sync correctness and cost: close-out through a full sync, merged means on the default branch, shots across
re-claims, GitHub outages, what a sync reads of an unchanged PR, and how much the commands print. gh is faked."""
import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grw  # noqa: E402
import grw_work  # noqa: E402
from test_acceptance import AcceptanceGh, pr as merged_pr  # noqa: E402
from test_crew import Base, FakePrGh, issue, note, pr  # noqa: E402


class FullSync(Base):
    """`session start` runs the full sync. The close-out tests used to run issue-sync alone, which hid the fault."""
    profile_extra = {"work": {"issues": {"repo": "o/r", "lane_bug": "bugs", "lane_feature": "features"}}}

    def setUp(self):
        super().setUp()
        self.fake = AcceptanceGh()
        for name, fn in (("gh", self.fake.run), ("gh_json", self.fake.api)):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)
        self.asked = []  # PRs the general check asked gh about
        self.addCleanup(setattr, grw, "pr_state", grw.pr_state)
        grw.pr_state = lambda number, repo=None: self.asked.append(str(number)) or "MERGED"
        self.fake.issues = [issue(1, "Crash on load")]
        self.item = self.run_grw("issue-sync")[1]["new"][0]
        self.run_grw("issue-accept", self.item)
        self.run_grw("claim", self.item)
        self.run_grw("issue-pr", self.item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t",
                     "--verify", "Load the old save: the map opens")

    def row(self, item_id=None):
        return grw_work.find_item(grw.Store(self.state).items(), item_id or self.item)

    def set_issues(self, **more):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        profile["work"]["issues"].update(more)
        path.write_text(json.dumps(profile), encoding="utf-8")

    def test_a_merged_pr_on_an_open_issue_comes_back_as_close_out(self):
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        code, out = self.run_grw("sync")
        self.assertEqual((code, out["issues"]["closeout"], out["pr"]), (0, [self.item], []))
        self.assertEqual(self.asked, [])  # the general PR check left the issue's item alone
        self.assertEqual((self.row()["state"], self.row()["closeout"]), ("ready", True))
        nxt = self.run_grw("next", "--no-probe")[1]["next"]
        self.assertEqual((nxt["id"], nxt["action"]), (self.item, "close-out-issue"))

    def test_session_start_offers_the_close_out(self):
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        started = self.run_grw("session", "start", "--no-probe")[1]
        self.assertEqual(started["sync"]["issues"]["closeout"], [self.item])
        self.assertEqual(started["next"]["next"]["action"], "close-out-issue")

    def test_another_open_pr_naming_the_issue_keeps_it_waiting(self):
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.fake.open_prs = [{"number": 12, "title": "Part two", "body": "Refs #1", "user": {"login": "agent"}}]
        self.assertEqual(self.run_grw("sync")[1]["issues"]["closeout"], [])
        self.assertEqual(self.row()["state"], "waiting-on-human")

    def test_merged_and_the_issue_closed_finishes_the_item(self):
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.fake.issues = []  # Closes #1 closed it on the merge
        self.assertEqual(self.run_grw("sync")[1]["issues"]["closed"], [self.item])
        self.assertEqual((self.row()["state"], self.row()["oracle"]), ("done", "human"))
        self.assertIn("PR 9 merged", self.row()["evidence"])

    def test_an_issue_closed_while_its_pr_is_open_keeps_waiting_on_the_pr(self):
        self.fake.pulls[9] = {"state": "open", "merged_at": None}
        self.fake.issues = []
        self.assertEqual(self.run_grw("sync")[1]["issues"]["closed"], [])
        self.assertEqual(self.row()["state"], "waiting-on-human")

    def test_a_pr_closed_without_merging_sends_the_item_back_with_a_note(self):
        self.fake.pulls[9] = {"state": "closed", "merged_at": None}
        self.assertEqual(self.run_grw("sync")[1]["issues"]["pr_closed"], [self.item])
        self.assertEqual(self.row()["state"], "ready")
        self.assertIn("closed without merging", self.row()["checkpoints"][-1]["note"])

    def test_merged_into_a_stacked_branch_is_not_merged_yet(self):
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z", "base": {"ref": "feat/stack"}, "merge_commit_sha": "abc"}
        out = self.run_grw("sync")[1]["issues"]
        self.assertEqual((out["closeout"], out["not_on_default"]), ([], [{"id": self.item, "pr": "9"}]))
        self.assertEqual(self.row()["state"], "waiting-on-human")
        self.assertIn("not on the default branch", self.row()["waits_for"])
        self.fake.compares["abc"] = {"status": "behind"}  # the stack reached main
        self.assertEqual(self.run_grw("sync")[1]["issues"]["closeout"], [self.item])

    def test_with_acceptance_labels_the_close_out_look_comes_first_and_comments_once(self):
        self.set_issues(acceptance={"enabled": True})
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.fake.closed_prs = [merged_pr(9, "Moves #1 to ready for acceptance")]
        before = len(self.fake.comments_posted())
        out = self.run_grw("sync")[1]["issues"]
        self.assertEqual((out["closeout"], out["acceptance"]["labelled"], out["acceptance"]["closeout_first"]), ([self.item], [], [1]))
        self.assertEqual((len(self.fake.comments_posted()), self.fake.edits()), (before, []))
        self.assertEqual(self.run_grw("issue-close", self.item, "--evidence", "each part checked")[0], 0)
        self.assertEqual(len(self.fake.comments_posted()), before + 1)
        self.assertIn("ready for acceptance", self.fake.edits()[-1])

    def test_the_open_pr_list_is_asked_for_once_per_sync(self):
        self.set_issues(acceptance={"enabled": True})
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.fake.issues.append(issue(2, "Typo"))
        self.fake.closed_prs = [merged_pr(5, "Closes #2")]
        self.fake.pages_asked.clear()
        self.run_grw("sync")
        self.assertEqual(len([p for p in self.fake.pages_asked if "/pulls?state=open" in p]), 1)
        self.assertEqual(len([p for p in self.fake.pages_asked if p.endswith("/pulls/9")]), 1)

    def test_an_item_with_no_issue_still_goes_through_the_general_check(self):
        loose = self.add("shop screen")
        self.run_grw("wait-human", loose, "--person", "pat", "--pr", "7")
        self.assertEqual([r["id"] for r in self.run_grw("sync")[1]["pr"]], [loose])
        self.assertEqual(self.asked, ["7"])


class MergedWhere(unittest.TestCase):
    def setUp(self):
        self.compare = {"status": "diverged"}
        for name, fn in (("gh_json", lambda path: {"default_branch": "main"} if path == "repos/o/r" else self.compare),):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)

    def data(self, base):
        return {"state": "MERGED", "baseRefName": base, "mergeCommit": {"oid": "abc"}, "url": "https://github.com/o/r/pull/7"}

    def test_a_merge_into_the_default_branch_is_merged(self):
        self.assertEqual(grw.merged_where(self.data("main")), "MERGED")

    def test_a_merge_into_another_branch_waits_until_it_lands(self):
        self.assertEqual(grw.merged_where(self.data("feat/stack")), "ELSEWHERE")
        self.compare = {"status": "behind"}
        self.assertEqual(grw.merged_where(self.data("feat/stack")), "MERGED")

    def test_elsewhere_leaves_the_item_waiting_and_says_why(self):
        item = {"id": "g1", "pr": "7", "state": "waiting-on-human"}
        self.assertFalse(grw.apply_pr_state(item, "ELSEWHERE"))
        self.assertEqual(item["state"], "waiting-on-human")
        self.assertIn("not on the default branch", item["waits_for"])


class ShotsAcrossClaims(Base):
    def later(self, hours):
        os.environ["GRINDWRIGHT_NOW"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() + hours * 3600))
        self.addCleanup(os.environ.pop, "GRINDWRIGHT_NOW", None)

    def shot(self, item):
        self.run_grw("claim", item)
        path = self.root / "shop.png"
        path.write_bytes(b"png")
        os.utime(path, (time.time() + 2, time.time() + 2))  # taken two seconds into the claim
        return ("done", item, "--evidence", "e", "--oracle", "boot", "--shots", "shop.png")

    def test_a_shot_from_the_first_claim_is_still_evidence_after_a_second_claim(self):
        item = self.add("shop screen layout")
        done = self.shot(item)
        self.run_grw("session", "release")  # the session ended, or handed the item on
        self.later(1)
        self.run_grw("claim", item)
        self.assertEqual(self.run_grw(*done)[0], 0)
        self.assertNotIn("began", grw_work.find_item(grw.Store(self.state).items(), item))

    def test_a_redo_asks_for_shots_of_the_new_pass(self):
        item = self.add("shop screen layout")
        done = self.shot(item)
        self.run_grw("redo", item, "the buttons overlap")
        self.later(1)
        self.run_grw("claim", item)
        code, out = self.run_grw(*done)
        self.assertEqual(code, 2)
        self.assertIn("older than the item's start", out["refused"][0])


class GitHubOutage(Base):
    profile_extra = {"work": {"issues": {"repo": "o/r", "lane_bug": "bugs", "lane_feature": "features"}}}

    def patch(self, owner, name, value):
        self.addCleanup(setattr, owner, name, getattr(owner, name))
        setattr(owner, name, value)

    def test_a_gh_call_that_hangs_is_a_refusal_not_a_crash(self):
        def hang(*argv, **kwargs):
            raise subprocess.TimeoutExpired(argv[0], kwargs.get("timeout"))
        self.patch(grw_work.shutil, "which", lambda name: "gh")
        self.patch(grw_work.subprocess, "run", hang)
        with self.assertRaises(grw_work.GhDown) as caught:
            grw_work.gh("api", "repos/o/r/issues")
        self.assertIn("no answer", caught.exception.reasons[0])
        code, out = self.run_grw("sync")  # the other lanes still sync
        self.assertEqual(code, 0)
        self.assertIn("no answer", out["issues"]["error"][0])

    def test_an_error_page_where_json_was_due_is_a_refusal(self):
        self.patch(grw_work, "gh", lambda *argv, stdin=None: "<html>502 Bad Gateway</html>")
        with self.assertRaises(grw_work.GhDown):
            grw_work.gh_json("repos/o/r/issues")
        code, out = self.run_grw("sync")
        self.assertEqual(code, 0)
        self.assertIn("not JSON", out["issues"]["error"][0])

    def test_no_answer_is_not_a_missing_file(self):
        def down(*argv, stdin=None):
            raise grw_work.GhDown(["gh api gave no answer"])

        def missing(*argv, stdin=None):
            raise grw_work.Refused(["gh api failed: Not Found (HTTP 404)"])
        self.patch(grw_work, "gh", down)
        with self.assertRaises(grw_work.GhDown):
            grw_work._exists("o/r", "docs/a.png", "main")
        self.patch(grw_work, "gh", missing)
        self.assertFalse(grw_work._exists("o/r", "docs/a.png", "main"))


class CountingPrGh(FakePrGh):
    def __init__(self):
        super().__init__()
        self.paths, self.tip = [], "t1"

    def api(self, path):
        self.paths.append(path)
        if "/git/ref/heads/" in path:
            return {"object": {"sha": self.tip}}
        return super().api(path)

    def asked(self, part):
        return len([p for p in self.paths if p.endswith(part)])


def moving(number, updated="2026-01-02T00:00:00Z", head="h1"):
    return dict(pr(number), updated_at=updated, body="", html_url=f"https://github.com/o/r/pull/{number}",
                head={"ref": f"branch-{number}", "sha": head}, base={"ref": "main"})


class UnchangedPrs(Base):
    """A PR that has not moved since the last sync costs no calls."""
    profile_extra = {"work": {"prs": {"repo": "o/r", "lane": "bugs"}}}

    def setUp(self):
        super().setUp()
        self.fake = CountingPrGh()
        for name, fn in (("gh", self.fake.run), ("gh_json", self.fake.api)):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)
        self.addCleanup(setattr, grw_work, "MERGEABLE_WAIT", grw_work.MERGEABLE_WAIT)
        grw_work.MERGEABLE_WAIT = 0
        self.fake.prs = [moving(1)]

    def sync(self, *flags):
        self.fake.paths.clear()
        code, out = self.run_grw("pr-sync", *flags)
        self.assertEqual(code, 0, out)
        return out

    def reads(self):
        return (self.fake.asked("/issues/1/comments?per_page=100"), self.fake.asked("/pulls/1"))

    def test_the_first_sync_reads_each_thing_once(self):
        self.assertEqual(self.sync()["read"], {"open": 1, "comments": 1, "mergeable": 1})
        self.assertEqual(self.reads(), (1, 1))  # the review and image checks share one read of the comments

    def test_a_pr_that_has_not_moved_is_not_read_again(self):
        self.sync()
        self.assertEqual(self.sync()["read"], {"open": 1, "comments": 0, "mergeable": 0})
        self.assertEqual(self.reads(), (0, 0))

    def test_a_new_comment_moves_updated_at_and_is_read(self):
        self.sync()
        self.fake.prs = [moving(1, updated="2026-01-03T00:00:00Z")]
        self.fake.comments = [note(10)]
        out = self.sync()
        self.assertEqual((len(out["new"]), self.reads()), (1, (1, 0)))

    def test_a_moved_base_branch_asks_for_mergeability_again(self):
        self.sync()
        self.fake.tip = "t2"
        self.fake.detail[1] = {"mergeable": False, "mergeable_state": "dirty", "html_url": "u1",
                               "head": {"sha": "h1", "ref": "branch-1"}, "base": {"sha": "t2", "ref": "main"}}
        out = self.sync()
        self.assertEqual((len(out["conflicts"]), self.reads()), (1, (0, 1)))

    def test_unknown_mergeability_is_asked_again_next_time(self):
        self.fake.detail[1] = {"mergeable": None, "mergeable_state": "unknown"}
        self.sync()
        self.assertEqual(self.sync()["read"]["mergeable"], 1)

    def test_full_and_a_day_old_read_both_read_again(self):
        self.sync()
        self.assertEqual(self.sync("--full")["read"]["comments"], 1)
        path = self.state / grw_work.WATCH_FILE
        watch = json.loads(path.read_text(encoding="utf-8"))
        watch["o/r"]["1"]["read"] = "2020-01-01T00:00:00"
        path.write_text(json.dumps(watch), encoding="utf-8")
        self.assertEqual(self.sync()["read"]["comments"], 1)

    def test_a_pr_that_has_not_moved_is_still_checked_for_pictures(self):
        self.sync()
        store = grw.Store(self.state)
        items = [i for i in store.items() if not i.get("shots_of")]  # opened before the pictures rule
        store.save_items(items)
        out = self.sync()
        self.assertEqual(out["read"]["comments"], 0)
        self.assertEqual(len(out["shots"]), 1)
        self.assertEqual(self.reads(), (0, 0))

    def test_a_closed_pr_leaves_the_watch_file(self):
        self.sync()
        self.fake.prs = []
        self.sync()
        self.assertEqual(json.loads((self.state / grw_work.WATCH_FILE).read_text(encoding="utf-8")), {"o/r": {}})


class SlotCount(Base):
    profile_extra = {"work": {"issues": {"repo": "o/r", "lane_bug": "bugs", "lane_feature": "features"},
                              "prs": {"repo": "o/r", "cap": 2, "authors": ["agent"], "images": False}}}

    def setUp(self):
        super().setUp()
        self.fake = AcceptanceGh()
        for name, fn in (("gh", self.fake.run), ("gh_json", self.fake.api)):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)
        self.fake.open_prs = [{"number": 4, "title": "Shop", "body": "", "user": {"login": "agent"}, "head": {"ref": "b4"}}]

    def lists(self):
        return len([p for p in self.fake.pages_asked if "/pulls?state=open" in p])

    def slots(self):
        return self.run_grw("rank", "--no-probe")[1]["pr_slots"]

    def test_the_count_is_kept_for_two_minutes(self):
        self.assertEqual(self.slots(), {"repo": "o/r", "open": 1, "cap": 2, "free": 1})
        self.assertEqual(self.lists(), 1)
        self.fake.open_prs = []
        self.assertEqual(self.slots()["open"], 1)  # no second call
        self.assertEqual(self.lists(), 1)
        real = time.time
        self.addCleanup(setattr, grw_work.time, "time", real)
        grw_work.time.time = lambda: real() + grw_work.SLOTS_SECONDS + 1
        self.assertEqual((self.slots()["open"], self.lists()), (0, 2))

    def test_a_sync_renews_it_and_next_asks_nothing(self):
        self.run_grw("sync")
        asked = self.lists()
        self.assertEqual(self.slots()["open"], 1)
        self.run_grw("next", "--no-probe")
        self.assertEqual(self.lists(), asked)

    def test_issue_pr_drops_it(self):
        self.fake.issues = [issue(1, "Crash on load")]
        item = self.run_grw("issue-sync")[1]["new"][0]
        self.run_grw("issue-accept", item)
        self.run_grw("claim", item)
        self.assertEqual(self.slots()["open"], 1)
        self.run_grw("issue-pr", item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t",
                     "--verify", "Load the old save: the map opens")
        self.assertFalse((self.state / grw_work.SLOTS_FILE).exists())


class Output(Base):
    def text(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            grw.main(["--state", str(self.state), *argv])
        return out.getvalue()

    def test_output_is_one_line_unless_pretty(self):
        self.add("alpha")
        plain = self.text("rank", "--no-probe")
        self.assertEqual(plain.count("\n"), 1)
        pretty = self.text("--pretty", "rank", "--no-probe")
        self.assertGreater(pretty.count("\n"), 5)
        self.assertEqual(json.loads(plain), json.loads(pretty))
        refused = self.text("issue-sync")  # no work.issues block: a refusal
        self.assertEqual((refused.count("\n"), json.loads(refused)["ok"]), (1, False))

    def test_the_profile_can_make_indented_the_default(self):
        self.add("alpha")
        plain = self.text("rank", "--no-probe")
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        path.write_bytes(json.dumps(dict(profile, pretty=True)).encode("utf-8"))
        pretty = self.text("rank", "--no-probe")
        self.assertGreater(pretty.count("\n"), 5)
        self.assertEqual(json.loads(plain), json.loads(pretty))
        self.assertGreater(self.text("issue-sync").count("\n"), 1)  # a refusal follows the profile too
        self.assertEqual(self.text("--no-pretty", "rank", "--no-probe").count("\n"), 1)  # the flag wins
        path.write_bytes(json.dumps(dict(profile, pretty="yes")).encode("utf-8"))
        self.assertEqual(self.text("rank", "--no-probe").count("\n"), 1)  # only true turns it on

    def test_rank_prints_the_top_and_the_totals(self):
        for n in range(12):
            self.add(f"item number {n} of the batch")
        rank = self.run_grw("rank", "--no-probe")[1]
        self.assertEqual((len(rank["ranked"]), rank["ranked_total"]), (10, 12))
        self.assertEqual(len(self.run_grw("rank", "--no-probe", "--top", "3")[1]["ranked"]), 3)
        whole = self.run_grw("rank", "--no-probe", "--all")[1]
        self.assertEqual(len(whole["ranked"]), 12)
        self.assertNotIn("ranked_total", whole)
        self.assertEqual([r["id"] for r in rank["ranked"]], [r["id"] for r in whole["ranked"]][:10])

    def waiting(self, person, about="the shop"):
        item = self.add(f"a question for {person} about {about}")
        self.assertEqual(self.run_grw("wait-human", item, "--person", person, "--why", "a chat question")[0], 0)
        return item

    def test_session_start_counts_the_waits_and_sync_still_lists_them(self):
        for person, about in (("pat", "the shop"), ("pat", "the map"), ("sam", "the music")):
            self.waiting(person, about)
        started = self.run_grw("session", "start", "--no-probe")[1]["sync"]
        self.assertEqual(started["still_waiting"]["on_people"], {"pat": 2, "sam": 1})
        self.assertNotIn('"id"', json.dumps(started["still_waiting"]))  # counts, not a row per item
        self.assertNotIn("answers", started)  # nothing moved, so nothing is printed for it
        self.assertEqual(len(self.run_grw("sync")[1]["still_waiting"]), 3)

    def test_a_long_deferred_list_is_cut_with_its_total(self):
        gate = self.waiting("pat")
        for n in range(12):
            self.add(f"blocked item number {n}", "--blocked-by", gate)
        self.assertEqual(len(self.run_grw("rank", "--no-probe", "--all")[1]["deferred"]), 12)
        nxt = self.run_grw("next", "--no-probe")[1]
        self.assertEqual((len(nxt["deferred"]), nxt["deferred_total"]), (10, 12))
        self.run_grw("discover")
        check = self.run_grw("session", "check", "--no-probe")[1]
        self.assertEqual((len(check["deferred"]), check["deferred_total"]), (10, 12))


if __name__ == "__main__":
    unittest.main()


class OldestPython(unittest.TestCase):
    """The skill must run on Python 3.9, and only the 3.9 jobs of the pipeline would notice a newer call."""

    def test_no_script_passes_newline_to_write_text(self):
        import ast
        scripts = Path(grw.__file__).resolve().parent
        found = []
        for path in sorted(scripts.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "write_text"
                        and any(k.arg == "newline" for k in node.keywords)):
                    found.append(f"{path.name}:{node.lineno}")
        self.assertEqual(found, [], "Path.write_text(newline=...) needs Python 3.10: write bytes instead")
