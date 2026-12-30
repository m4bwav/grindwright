"""What `next` offers and what holds a session open: another computer's lanes, one count for the review queue, every
blocker in one refusal, work a merge settled, and an agent's own comments. gh is faked."""
import json
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("GRINDWRIGHT_REPORT", "off")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grw  # noqa: E402
import grw_work  # noqa: E402
import test_crew  # noqa: E402
import test_grw  # noqa: E402
import test_sync_fixes  # noqa: E402
from test_crew import FakePrGh, issue, note, pr  # noqa: E402


def fields(folder, item_id, **more):
    store = grw.Store(folder)
    items = store.items()
    item = grw.find_item(items, item_id)
    item.update(more)
    store.save_items(items)
    return item


def later(state):
    """More than two minutes on: the list of open PRs that the last command read counts no more."""
    (state / grw_work.SLOTS_FILE).unlink(missing_ok=True)


class Lanes(test_grw.Base):
    def setUp(self):
        super().setUp()
        os.environ["GRINDWRIGHT_MACHINE"] = "Desk"
        self.addCleanup(os.environ.pop, "GRINDWRIGHT_MACHINE", None)
        self.card = self.add("Card art", 5, 0, "maint")
        self.code = self.add("Fix the crash", 2)

    def ranked(self, **machines):
        self.profile({"machines": machines})
        out = self.grw("rank", "--no-probe")
        return {r["id"] for r in out["ranked"]}, {d["id"]: " ".join(d["why"]) for d in out["deferred"]}

    def test_only_the_lanes_of_this_computer_are_offered(self):
        for mine in ({"lanes": ["code"]}, {"skip_lanes": ["maint"]}):
            ranked, deferred = self.ranked(desk=mine, laptop={"lanes": ["maint"]})
            self.assertEqual(ranked, {self.code}, mine)
            self.assertIn("another computer's", deferred[self.card])

    def test_a_computer_without_an_entry_or_an_empty_one_gets_every_lane(self):
        for machines in ({}, {"laptop": {"lanes": ["maint"]}}, {"desk": {}}, {"desk": None}):
            self.assertEqual(self.ranked(**machines)[0], {self.card, self.code}, machines)
        self.assertEqual(self.ranked(desk={"lanes": []})[0], set())

    def test_a_lane_as_plain_text_and_a_list_of_computers(self):
        self.assertEqual(self.ranked(desk={"lanes": "code"})[0], {self.code})
        self.assertEqual(self.ranked(desk={"skip_lanes": "maint", "note": "art PC"})[0], {self.code})
        for short in (["code"], "code"):  # lanes without a key are the ones it takes
            self.assertEqual(self.ranked(desk=short)[0], {self.code}, short)
        for odd in (5, True, {"lanes": 5}, {"lanes": {"code": 1}}):
            self.assertEqual(self.ranked(desk=odd)[0], {self.card, self.code}, odd)
            found = grw.profile_conflicts({"lanes": {"code": {}}, "machines": {"desk": odd}})
            self.assertEqual(len(found), 1, odd)
            self.assertIn("gets every lane", found[0])
        for odd in ([None], [["code"]]):
            self.assertIn("does not have", grw.profile_conflicts({"lanes": {"code": {}}, "machines": {"desk": odd}})[0])
        self.profile({"machines": ["desk"]})
        self.assertEqual(self.next_id(), self.card)
        self.assertIn("ignores it", grw.profile_conflicts({"machines": ["desk"]})[0])

    def test_drafts_of_another_lane_wait_too_but_the_owners_word_here_does_not(self):
        self.grw("hold", self.card, "--evidence", "e", "--person", "alex", "--no-shots", "none")
        self.assertEqual(self.ranked(desk={"lanes": ["code"]})[0], {self.code})
        for key in ("owner_note", "answered"):
            fields(self.state, self.card, state="ready", owner_note=None, answered=None)
            fields(self.state, self.card, **{key: True})
            self.assertIn(self.card, self.ranked(desk={"lanes": ["code"]})[0], key)

    def test_doctor_names_a_missing_computer_and_a_lane_that_does_not_exist(self):
        found = grw.profile_conflicts({"lanes": {"code": {}}, "machines": {"laptop": {"lanes": ["art"], "skip_lanes": ["code"]}}})
        self.assertEqual(len(found), 2)
        self.assertIn("(Desk)", found[0])
        self.assertTrue(found[1].endswith(": art"))
        self.assertEqual(grw.profile_conflicts({"lanes": {"code": {}}, "machines": {"desk": {"lanes": ["code"]}}}), [])

    def test_skip_refuses_what_it_cannot_skip(self):
        said = self.grw("skip", self.card, "--why", "not mine", expect=2)["refused"][0]
        self.assertIn("ledger item", said)
        self.assertIn("skip_lanes", said)
        self.assertIn("scan", self.grw("skip", "0123456789", "--why", "typo", expect=2)["refused"][0])
        self.profile({"work": {"tasks": {"path": "gone.md"}, "todo": {"path": "todo.md"}}})
        (Path(self.dir.name) / "todo.md").write_text("- Add rain (#4)\n", encoding="utf-8")
        key = grw_work.key_of("Add rain")
        for good in (key, key, "product:route:shop"):  # twice is harmless
            self.assertEqual(self.grw("skip", good, "--why", "done")["skipped"], good)


class ReviewCap(test_grw.Base):
    slots = test_grw.HumanQueue.slots
    fill_queue = test_grw.HumanQueue.fill_queue

    def drafted(self):
        list(self.fill_queue())  # alex's ledger queue is at its cap of 2
        item = self.add("The owner's own steps are left", 5, 20, "code", "--person", "alex")
        self.grw("hold", item, "--evidence", "e", "--person", "alex", "--no-shots", "none")
        return item

    def test_what_next_offers_wait_human_takes(self):
        item = self.drafted()
        self.slots(1)
        top = self.grw("next", "--no-probe")["next"]
        self.assertEqual((top["id"], top["action"]), (item, "ask-drafted"))
        self.assertEqual(self.grw("wait-human", item, "--why", "the owner's own steps")["id"], item)
        self.assertNotEqual(self.next_id(), item)

    def test_full_on_both_counts_it_is_neither_offered_nor_taken(self):
        item = self.drafted()
        self.slots(0)
        self.assertNotEqual(self.next_id(), item)
        self.assertIn("cap", self.grw("wait-human", item, "--why", "w", expect=2)["refused"][0])
        self.assertEqual(self.grw("wait-human", item, "--pr", "7")["id"], item)  # an open PR takes no new slot

    def test_without_slots_the_ledger_count_decides_for_both(self):
        item = self.drafted()
        self.assertNotEqual(self.next_id(), item)
        self.assertIn("cap", self.grw("wait-human", item, "--why", "w", expect=2)["refused"][0])


class SessionEnd(test_crew.Base):
    profile_extra = {"discover": []}

    def setUp(self):
        super().setUp()
        self.run_grw("session", "start", "--no-probe")

    def end(self, *more):
        return self.run_grw("session", "end", "--no-probe", *more)

    def test_one_refusal_lists_every_blocker_by_kind(self):
        first, second, merged = self.add("Fix the crash"), self.add("Old draft"), self.add("Merged change")
        fields(self.state, second, state="drafted", person="alex")
        fields(self.state, merged, state="done", pr="4", finished=grw.stamp())
        store = grw.Store(self.state)
        store.event("done", id=merged)
        code, out = self.end()
        self.assertEqual(code, 2)
        self.assertEqual({k: b["count"] for k, b in out["blockers"].items()},
                         {"work": 1, "ask-drafted": 1, "merged-pr-without-lesson": 1, "lessons-not-said": 0})
        self.assertEqual(out["blockers"]["work"]["items"], [f"{first}: Fix the crash"])
        self.assertIn("ask-drafted (1)", out["refused"][-1])
        self.assertIn("lessons-not-said", out["refused"][-1])
        check = self.run_grw("session", "check", "--no-probe")[1]
        self.assertEqual((check["may_stop"], sorted(check["blockers"])), (False, ["ask-drafted", "merged-pr-without-lesson", "work"]))

    def test_running_work_does_not_hide_the_rest(self):
        running, other = self.add("Fix the crash"), self.add("Add rain")
        self.run_grw("claim", running)
        out = self.end()[1]
        self.assertEqual(out["blockers"]["still-running"]["items"], [running])
        self.assertEqual(out["blockers"]["work"]["items"], [f"{other}: Add rain"])

    def test_the_look_for_new_work_is_named_before_it_is_the_last_thing_left(self):
        path = self.state / "profile.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text(encoding="utf-8")), discover=["test", "gaps"])), encoding="utf-8")
        (self.state / "road.json").write_text(json.dumps({"confirmed": True, "milestones": [{"id": "m1", "title": "Demo"}]}), encoding="utf-8")
        self.add("Fix the crash")
        self.assertEqual({k: b["items"] for k, b in self.end()[1]["blockers"].items() if k != "work"},
                         {"milestone-not-surveyed": ["m1"], "no-discovery-pass": ["grw.py discover, then test, gaps"]})

    def test_a_long_list_is_cut_but_counted(self):
        for n in range(12):
            self.add(f"{chr(97 + n) * 6} unrelated {chr(110 + n) * 7}")
        block = self.end()[1]["blockers"]["work"]
        self.assertEqual((block["count"], len(block["items"])), (12, 10))

    def test_nothing_left_ends_and_force_still_works(self):
        self.assertEqual(self.end()[0], 0)
        self.run_grw("session", "start", "--no-probe")
        self.add("Fix the crash")
        self.assertEqual(self.end("--force", "a real fault")[0], 0)

    def test_the_last_two_refusals_come_as_one(self):
        merged = self.add("Merged change")
        fields(self.state, merged, state="done", pr="4", finished=grw.stamp())
        grw.Store(self.state).event("done", id=merged)
        said = " ".join(self.end()[1]["refused"])
        self.assertIn("not yet triaged", said)
        self.assertIn("--no-lessons", said)


class SettledByAMerge(test_crew.Base):
    profile_extra = {"work": {"prs": {"repo": "o/r", "lane": "bugs", "cap": 9}}}

    def setUp(self):
        super().setUp()
        self.fake = FakePrGh()
        for name, fn in (("gh", self.fake.run), ("gh_json", self.api)):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)
        self.lists = 0
        self.shots = self.add("Show the finished work on PR #5")
        self.images = self.add("Fix image links on PR five")
        self.conflict = self.add("Resolve merge conflicts there")
        self.review = self.add("Address owner review on it")
        for item, key in ((self.shots, "shots_of"), (self.images, "images_of"), (self.conflict, "conflict_of"), (self.review, "review_of")):
            fields(self.state, item, **{key: 5}, pr_repo="o/r")

    def api(self, path):
        self.lists += "/pulls?state=open" in path
        if self.down:
            raise grw_work.GhDown(["no answer"])
        return self.fake.api(path)

    down = False

    def states(self):
        rows = {i["id"]: i for i in grw.Store(self.state).items()}
        return [rows[i]["state"] for i in (self.shots, self.images, self.conflict, self.review)]

    def merge(self, **more):
        self.fake.detail[5] = {"state": "closed", "merged_at": "2026-01-02T00:00:00Z", **more}

    def test_a_sync_drops_upkeep_of_a_merged_pr_and_keeps_the_owners_comments(self):
        self.merge()
        out = self.run_grw("pr-sync")[1]
        self.assertEqual(sorted(out["settled"]), sorted([self.shots, self.images, self.conflict]))
        self.assertEqual(self.states(), ["dropped"] * 3 + ["ready"])
        self.assertEqual(grw.find_item(grw.Store(self.state).items(), self.shots)["drop_why"], "PR #5 merged")

    def test_a_pr_that_is_opened_again_gets_its_upkeep_back_once(self):
        self.merge(merged_at=None)
        self.run_grw("pr-sync")
        self.fake.prs = [pr(5)]
        self.fake.detail[5] = {"mergeable": False, "mergeable_state": "dirty", "html_url": "u5",
                               "head": {"sha": "h", "ref": "branch-5"}, "base": {"sha": "b", "ref": "main"}}
        for _ in range(2):
            self.run_grw("pr-sync", "--full")
            live = [i for i in grw.Store(self.state).items() if i["state"] == "ready"]
            self.assertEqual([len([i for i in live if i.get(k) == 5]) for k in ("shots_of", "conflict_of")], [1, 1])

    def test_next_looks_again_before_it_offers_such_work(self):
        self.fake.prs = [pr(5)]
        self.assertEqual(self.run_grw("next", "--no-probe")[1]["next"]["id"], self.conflict)
        self.fake.prs = []
        self.merge(merged_at=None)
        self.assertEqual(self.run_grw("next", "--no-probe")[1]["next"]["id"], self.conflict)  # listed a moment ago
        later(self.state)
        self.assertEqual(self.run_grw("next", "--no-probe")[1]["next"]["id"], self.review)
        self.assertEqual(grw.find_item(grw.Store(self.state).items(), self.shots)["drop_why"], "PR #5 closed")

    def test_an_open_pr_or_an_odd_empty_list_drops_nothing(self):
        self.fake.detail[5] = {"state": "open", "merged_at": None}
        for self.fake.prs in ([pr(5)], []):
            self.run_grw("pr-sync")
            self.assertEqual(self.states(), ["ready"] * 4)

    def test_running_work_and_a_silent_github_are_left_alone(self):
        self.merge()
        fields(self.state, self.shots, state="running", session="solo")
        self.down = True
        self.assertEqual(self.run_grw("next", "--no-probe")[0], 0)
        self.assertEqual(self.states(), ["running"] + ["ready"] * 3)
        self.down = False
        self.run_grw("pr-sync")
        self.assertEqual(self.states(), ["running", "dropped", "dropped", "ready"])

    def test_one_look_serves_two_minutes_also_without_a_slot_cap(self):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        del profile["work"]["prs"]["cap"]  # nothing else reads the list then
        path.write_text(json.dumps(profile), encoding="utf-8")
        self.fake.prs = [pr(5)]
        for _ in range(3):
            self.run_grw("next", "--no-probe")
        self.assertEqual(self.lists, 1)

    def test_the_end_of_a_session_looks_whenever_the_last_list_was_read(self):
        self.run_grw("session", "start", "--no-probe")
        self.fake.prs = [pr(5)]
        self.run_grw("next", "--no-probe")
        self.fake.prs = []
        self.merge()
        self.run_grw("session", "check", "--no-probe")
        self.assertEqual(self.states(), ["ready"] * 4)
        self.assertEqual(self.run_grw("session", "end", "--no-probe")[1]["blockers"]["pr-comments"]["count"], 1)
        self.assertEqual(self.states(), ["dropped"] * 3 + ["ready"])

    def test_other_work_on_top_costs_no_look(self):
        for item in (self.shots, self.images, self.conflict, self.review):
            fields(self.state, item, state="done")
        self.add("Something else")
        self.run_grw("next", "--no-probe")
        seen = self.lists
        self.run_grw("next", "--no-probe")
        self.assertEqual(self.lists, seen)


class OwnComments(test_crew.PullRequestReviews):
    """The agent posts through the owner's account, so the author says nothing."""
    def found(self, *rows, login="agent"):
        self.fake.prs, self.fake.comments = [pr(1)], [dict(r, user={"login": login}) for r in rows]
        self.run_grw("pr-sync")
        return self.items()

    def test_what_an_agent_wrote_is_not_owner_review(self):
        rows = [note(n, body=body) for n, body in enumerate((
            "*From an agent.* The set is up.", "**I am an AI agent (x)**, not a person.", "### askwright: Which icon?\n\nq",
            "\n<!-- grw-images: a -->", "### askwright: answers applied: Which icon?", "done\n<!-- grindwright -->"))]
        self.assertEqual(self.found(*rows), [])

    def test_the_owner_and_other_peoples_agents_are_still_heard(self):
        cid = 0
        for body, login in (("please rename", "agent"), ("> *From an agent.* The set is up.\n\nNo, smaller.", "agent"),
                            ("*From an agent.* This breaks the save.", "someone"), ("### askwright answers: Which icon?\n\nB", "agent")):
            with self.subTest(body):
                cid += 1
                self.assertEqual(self.found(note(cid, body=body), login=login)[0]["pr_seen"][-1], f"c{cid}")

    def test_answers_already_applied_are_settled(self):
        answers = note(1, body="### askwright answers: Which icon?\n\nB", at="2026-01-02T00:00:00Z")
        applied = note(2, body="### askwright: answers applied: Which icon?", at="2026-01-03T00:00:00Z")
        self.assertEqual(self.found(answers, applied), [])
        later = note(3, body="### askwright answers: Which icon?\n\nA after all", at="2026-01-04T00:00:00Z")
        self.assertEqual(self.found(answers, applied, later)[0]["pr_seen"], ["c3"])

    def test_an_outsider_cannot_settle_an_answer(self):
        answers = note(1, body="### askwright answers: Which icon?\n\nB")
        applied = note(2, assoc="NONE", body="### askwright: answers applied: Which icon?", at="2026-01-03T00:00:00Z")
        self.assertEqual(len(self.found(answers, applied)), 1)


class CloseOut(test_sync_fixes.FullSync):
    def offered(self):
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.run_grw("sync")
        self.assertEqual(self.row()["closeout"], True)
        later(self.state)

    def open_pr(self, body, number=12):
        self.fake.open_prs = [{"number": number, "title": "Second part", "body": body, "user": {"login": "agent"}, "html_url": f"https://x/{number}"}]

    def test_a_pr_opened_since_takes_the_close_out_back(self):
        for command in (("next", "--no-probe"), ("sync",)):
            with self.subTest(command):
                fields(self.state, self.item, state="waiting-on-human", pr="9", closeout=False)
                self.fake.open_prs = []
                self.offered()
                self.open_pr("Moves #1 to ready for acceptance")
                self.run_grw(*command)
                row = self.row()
                self.assertEqual((row["state"], row["closeout"], row["pr"], row["pr_url"]), ("waiting-on-human", False, "12", "https://x/12"))

    def test_once_that_pr_merged_the_close_out_comes_again(self):
        self.offered()
        self.open_pr("Refs #1")
        self.run_grw("next", "--no-probe")
        self.fake.open_prs = []
        self.fake.pulls[12] = {"merged_at": "2026-01-03T00:00:00Z"}
        self.assertEqual(self.run_grw("sync")[1]["issues"]["closeout"], [self.item])
        self.assertEqual(self.row()["merged_pr"], "12")

    def test_issue_pr_after_the_look_clears_the_mark(self):
        self.offered()
        self.run_grw("claim", self.item)
        code, out = self.run_grw("issue-pr", self.item, "--no-shots", "no visible change", "--branch", "b2", "--title", "Second half", "--why", "g",
                                 "--why-not", "r", "--evidence", "t", "--verify", "Load the old save: the map opens")
        self.assertEqual((code, self.row()["state"], self.row().get("closeout")), (0, "waiting-on-human", None), out)

    def test_a_passing_mention_waits_and_keeps_the_merged_pr(self):
        self.offered()
        self.open_pr("Found while looking at #1")
        self.run_grw("next", "--no-probe")
        self.assertEqual((self.row()["state"], self.row()["pr"]), ("waiting-on-human", "9"))
        self.fake.open_prs = []
        self.assertEqual(self.run_grw("sync")[1]["issues"]["closeout"], [self.item])

    def test_a_pr_that_names_another_issue_changes_nothing(self):
        self.offered()
        self.open_pr("Closes #12")
        self.assertEqual(self.run_grw("next", "--no-probe")[1]["next"]["action"], "close-out-issue")


class IssueReplies(test_crew.Issues):
    def test_only_a_persons_comment_reopens_an_answered_issue(self):
        self.fake.issues = [issue(1, "Crash on load")]
        item = self.synced()[0]
        self.run_grw("issue-reply", item, "--why", "needs a save file")
        run, self.fake.run = self.fake.run, lambda *a, stdin=None: '{"login": "agent"}' if a[:2] == ("api", "user") else run(*a, stdin=stdin)
        grw_work.gh = self.fake.run
        for day, login, body, reopened in ((2, "agent", "*From an agent.* Still open.", []), (3, "agent", "Here is the save.", [item])):
            at = f"2099-02-0{day}T00:00:00Z"
            self.fake.issues = [issue(1, "Crash on load", updated=at)]
            self.fake.comments = [dict(note(day, body=body, at=at), user={"login": login})]
            self.assertEqual(self.run_grw("issue-sync")[1]["reopened"], reopened, body)


def only_own_tests(cls):
    """The base class brings tests that already run in its own file."""
    for name in dir(cls):
        if name.startswith("test_") and name not in vars(cls):
            setattr(cls, name, None)


only_own_tests(OwnComments)
only_own_tests(CloseOut)
only_own_tests(IssueReplies)


if __name__ == "__main__":
    unittest.main()
