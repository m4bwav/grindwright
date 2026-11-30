"""Verification steps on the issue, the PR or both (work.issues.verification). gh is faked."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grw  # noqa: E402
import grw_work  # noqa: E402
from test_crew import Base, FakeGh, issue  # noqa: E402

COMMENT = "https://github.com/o/r/issues/1#issuecomment-555"


class VerifyGh(FakeGh):
    def __init__(self):
        super().__init__()
        self.pr_body = ""

    def run(self, *argv, stdin=None):
        out = super().run(*argv, stdin=stdin)
        if argv[:2] == ("pr", "create"):
            self.pr_body = stdin
        if argv[:2] == ("pr", "view"):
            return json.dumps({"body": self.pr_body})
        if argv[:2] == ("pr", "edit"):
            self.pr_body = stdin
        if argv[:2] == ("issue", "comment"):
            return COMMENT + "\n"
        return out

    def sent(self, *head):
        return [text for call, text in zip(self.calls, self.stdin) if call[:len(head)] == head]


class VerifyBase(Base):
    profile_extra = {"work": {"issues": {"repo": "o/r", "lane_bug": "bugs", "lane_feature": "features"}}}
    steps = ("--verify", "Load the old save: the map opens", "--verify", "2. Open the shop: prices show")

    def setUp(self):
        super().setUp()
        self.fake = VerifyGh()
        for name, fn in (("gh", self.fake.run), ("gh_json", self.fake.api)):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)
        self.fake.issues = [issue(1, "Crash on load")]
        self.item = self.run_grw("issue-sync")[1]["new"][0]
        self.run_grw("issue-accept", self.item)
        self.run_grw("claim", self.item)

    def where(self, value):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        profile["work"]["issues"]["verification"] = value
        path.write_text(json.dumps(profile), encoding="utf-8")

    def open_pr(self, *steps):
        return self.run_grw("issue-pr", self.item, "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r",
                            "--evidence", "t", *(steps or self.steps))

    def row(self):
        return grw_work.find_item(grw.Store(self.state).items(), self.item)


class Verify(VerifyBase):
    def test_default_puts_the_steps_on_the_issue_only(self):
        code, out = self.open_pr()
        self.assertEqual((code, out["verify"]), (0, "issue"))
        comment = self.fake.sent("issue", "comment")[-1]
        self.assertIn("## How to verify\n\n1. Load the old save: the map opens\n2. Open the shop: prices show", comment)
        self.assertIn(out["pr"], comment)
        self.assertNotIn("How to verify", self.fake.pr_body)
        self.assertEqual(len(self.fake.sent("issue", "comment")), 1)
        row = self.row()["verify"]
        self.assertEqual((row["where"], row["comment"], len(row["steps"])), ("issue", COMMENT, 2))

    def test_pr_puts_them_in_the_pr_body_and_the_issue_points_there(self):
        self.where("pr")
        self.assertEqual(self.open_pr()[0], 0)
        self.assertIn("## How to verify\n\n1. Load the old save", self.fake.pr_body)
        self.assertLess(self.fake.pr_body.index("How to verify"), self.fake.pr_body.index(grw_work.MARKER))
        comment = self.fake.sent("issue", "comment")[-1]
        self.assertNotIn("Load the old save", comment)
        self.assertIn("in the pull request", comment)
        self.assertNotIn("comment", self.row()["verify"])

    def test_both_writes_them_in_both_places(self):
        self.where("both")
        self.open_pr()
        for text in (self.fake.pr_body, self.fake.sent("issue", "comment")[-1]):
            self.assertIn("2. Open the shop: prices show", text)

    def test_no_steps_or_a_placeholder_opens_no_pr(self):
        for steps in ((), ("--verify", "TODO"), ("--verify", "Run it", "--verify", " n/a ")):
            code, out = self.run_grw("issue-pr", self.item, "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r",
                                     "--evidence", "t", *steps)
            self.assertEqual(code, 2, steps)
            self.assertIn("--verify", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])

    def test_an_unknown_setting_is_refused_with_the_choices(self):
        self.where("ticket")
        code, out = self.open_pr()
        self.assertEqual(code, 2)
        self.assertIn('"issue", "pr", "both" or "none"', out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])

    def test_none_asks_for_no_steps_and_writes_none(self):
        self.where("none")
        code, out = self.run_grw("issue-pr", self.item, "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t")
        self.assertEqual((code, out["verify"]), (0, "none"))
        comment = self.fake.sent("issue", "comment")[-1]
        self.assertIn("Pull request for review: " + out["pr"], comment)
        for text in (comment, self.fake.pr_body):
            self.assertNotIn("verify", text.lower())
        self.assertNotIn("verify", self.row())
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.run_grw("issue-sync")
        self.assertEqual(self.run_grw("issue-close", self.item, "--evidence", "checked each part")[0], 0)
        self.assertNotIn("verify", self.fake.sent("issue", "comment")[-1].lower())

    def test_none_ignores_steps_given_anyway_and_refuses_issue_verify(self):
        self.where("none")
        self.assertEqual(self.open_pr()[0], 0)
        self.assertNotIn("Load the old save", self.fake.pr_body + self.fake.sent("issue", "comment")[-1])
        code, out = self.run_grw("issue-verify", self.item, "--verify", "Load the old save: the map opens")
        self.assertEqual(code, 2)
        self.assertIn('"none"', out["refused"][0])
        self.assertEqual(len(self.fake.sent("issue", "comment")), 1)

    def test_banned_words_in_a_step_are_refused_before_the_pr_opens(self):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        profile["text_bans"] = ["delve"]
        path.write_text(json.dumps(profile), encoding="utf-8")
        self.assertEqual(self.open_pr("--verify", "Delve into the shop: prices show")[0], 2)
        self.assertEqual(self.fake.calls, [])

    def test_a_step_of_several_lines_stays_one_list_item(self):
        self.open_pr("--verify", "Run the importer:\n`tool import a.csv`\nIt prints 3 rows")
        self.assertIn("1. Run the importer:\n   `tool import a.csv`\n   It prints 3 rows", self.fake.sent("issue", "comment")[-1])

    def test_issue_verify_edits_the_comment_and_the_pr_body_in_place(self):
        self.where("both")
        self.open_pr()
        code, out = self.run_grw("issue-verify", self.item, "--verify", "Start a new game: the intro plays")
        self.assertEqual((code, out["steps"], out["comment"]), (0, 1, COMMENT))
        patch = [c for c in self.fake.calls if c[:3] == ("api", "-X", "PATCH")]
        self.assertEqual([c[3] for c in patch], ["repos/o/r/issues/comments/555"])
        self.assertEqual(len(self.fake.sent("issue", "comment")), 1)  # no second comment
        edited = self.fake.sent("api")[-1]
        self.assertIn("1. Start a new game: the intro plays", edited)
        self.assertIn(grw_work.MARKER, edited)
        self.assertNotIn("Load the old save", edited)
        self.assertEqual(self.fake.pr_body.count("## How to verify"), 1)
        self.assertIn("Start a new game", self.fake.pr_body)
        self.assertNotIn("Load the old save", self.fake.pr_body)
        self.assertIn("## What was checked", self.fake.pr_body)
        self.assertEqual(self.row()["verify"]["steps"], ["Start a new game: the intro plays"])
        self.assertEqual([e["pr"] for e in grw.Store(self.state).events() if e["type"] == "verify"], ["9"])

    def test_issue_verify_covers_a_pr_opened_without_steps(self):
        self.where("both")
        items = grw.Store(self.state).items()
        grw_work.find_item(items, self.item).update({"pr": "9", "pr_url": "https://github.com/o/r/pull/9"})
        grw.Store(self.state).save_items(items)
        self.fake.pr_body = f"Closes #1\n\n## What was checked\nt\n\n{grw_work.MARKER}\n"
        self.assertEqual(self.run_grw("issue-verify", "#1", "--verify", "Load the old save: the map opens")[0], 0)
        self.assertIn("https://github.com/o/r/pull/9", self.fake.sent("issue", "comment")[-1])
        self.assertLess(self.fake.pr_body.index("How to verify"), self.fake.pr_body.index(grw_work.MARKER))
        self.assertTrue(self.fake.pr_body.startswith("Closes #1"))

    def test_issue_verify_needs_a_pr(self):
        code, out = self.run_grw("issue-verify", self.item, "--verify", "Load the old save: the map opens")
        self.assertEqual(code, 2)
        self.assertIn("no pull request yet", out["refused"][0])

    def test_the_close_comment_links_the_steps(self):
        self.open_pr()
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.assertEqual(self.run_grw("issue-sync")[1]["closeout"], [self.item])
        self.assertEqual(self.run_grw("issue-close", self.item, "--evidence", "checked each part")[0], 0)
        self.assertIn("Steps to verify it: " + COMMENT, self.fake.sent("issue", "comment")[-1])

    def test_the_close_comment_names_the_pr_when_the_steps_are_only_there(self):
        self.where("pr")
        self.open_pr()
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.run_grw("issue-sync")
        self.run_grw("issue-close", self.item, "--evidence", "checked each part")
        self.assertIn("The steps to verify it are in PR #9.", self.fake.sent("issue", "comment")[-1])


class StepsReview(VerifyBase):
    """Work that changes a PR ends with its steps replaced or confirmed."""

    def setUp(self):
        super().setUp()
        self.open_pr()
        self.edit(self.item, lambda row: row["verify"].update(at="2020-01-01T00:00:00"))  # written before the review work began
        self.fix = self.add("Address owner review on PR #9")
        self.edit(self.fix, lambda row: row.update(review_of=9, pr_repo="o/r"))
        self.run_grw("claim", self.fix)

    def edit(self, item_id, change):
        store = grw.Store(self.state)
        items = store.items()
        change(grw_work.find_item(items, item_id))
        store.save_items(items)

    def done(self, *more):
        return self.run_grw("done", self.fix, "--evidence", "pushed the fix", "--oracle", "tests", *more)

    def test_done_on_a_review_fix_is_refused_until_the_steps_are_looked_at(self):
        code, out = self.done()
        self.assertEqual(code, 2)
        self.assertEqual(out["steps"], ["Load the old save: the map opens", "Open the shop: prices show"])
        self.assertIn(f"issue-verify {self.item}", out["refused"][1])
        self.assertIn("--steps-hold", out["refused"][2])
        self.assertEqual(grw_work.find_item(grw.Store(self.state).items(), self.fix)["state"], "running")

    def test_steps_hold_records_the_look_and_finishes(self):
        self.assertEqual(self.done("--steps-hold", "  ")[0], 2)  # an empty reason is not a look
        self.assertEqual(self.done("--steps-hold", "the fix only renamed a variable")[0], 0)
        told = self.row()["verify"]
        self.assertEqual(told["held"], "the fix only renamed a variable")
        self.assertGreater(told["reviewed"], told["at"])
        self.assertEqual([e["pr"] for e in grw.Store(self.state).events() if e["type"] == "verify-held"], ["9"])
        self.assertEqual(len(self.fake.sent("issue", "comment")), 1)  # confirming posts nothing

    def test_issue_verify_during_the_work_satisfies_it(self):
        self.assertEqual(self.run_grw("issue-verify", self.item, "--verify", "Start a new game: the intro plays")[0], 0)
        self.assertEqual(self.done()[0], 0)

    def test_a_later_round_asks_again(self):
        self.assertEqual(self.done("--steps-hold", "nothing a person sees changed")[0], 0)
        self.edit(self.item, lambda row: row["verify"].update(reviewed="2020-01-02T00:00:00"))
        self.edit(self.fix, lambda row: row.update(state="ready"))  # new owner comments reopened it
        self.run_grw("claim", self.fix)
        self.assertEqual(self.done()[0], 2)

    def test_a_merge_conflict_item_is_gated_too(self):
        self.edit(self.fix, lambda row: (row.pop("review_of"), row.update(conflict_of=9)))
        self.assertEqual(self.done()[0], 2)

    def test_no_gate_without_steps_for_another_pr_or_when_off(self):
        self.edit(self.fix, lambda row: row.update(review_of=10))
        self.assertEqual(self.done()[0], 0)
        self.edit(self.fix, lambda row: row.update(review_of=9, state="ready"))
        self.run_grw("claim", self.fix)
        self.where("none")
        self.assertEqual(self.done()[0], 0)

    def test_sending_the_issue_item_back_to_review_of_its_pr_is_gated(self):
        self.edit(self.item, lambda row: row.update(state="ready"))  # the owner replied on the issue; more went on the PR branch
        self.run_grw("claim", self.item)
        self.edit(self.item, lambda row: row["verify"].update(at="2020-01-01T00:00:00"))
        code, out = self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")
        self.assertEqual(code, 2)
        self.assertIn("steps", out)
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat", "--steps-hold", "same behaviour")[0], 0)
        self.assertEqual(self.row()["verify"]["held"], "same behaviour")


if __name__ == "__main__":
    unittest.main()
