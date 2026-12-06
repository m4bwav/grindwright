"""Every PR shows its finished work: --shots in the PR body, checked against the branch, or --no-shots and why.
gh is faked; git is real."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grw  # noqa: E402
import grw_work  # noqa: E402
from test_verify import VerifyBase  # noqa: E402

SHOT = "pr-media/g1/menu.gif"


class Shots(VerifyBase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.commit("start", "README.md", when=1_000)
        self.git("checkout", "-q", "-b", "b")

    def git(self, *argv, when=None):
        env = dict(os.environ)
        if when:
            env.update(GIT_AUTHOR_DATE=f"@{when} +0000", GIT_COMMITTER_DATE=f"@{when} +0000")
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.com", *argv],
                              check=True, capture_output=True, text=True, env=env).stdout.strip()

    def commit(self, message, *files, when):
        for name in files:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(message, encoding="utf-8")
            self.git("add", name)
        self.git("commit", "-q", "-m", message, when=when)
        return self.git("rev-parse", "HEAD")

    def open_pr(self, *shots):
        return self.run_grw("issue-pr", self.item, "--branch", "b", "--title", "Bigger menu text", "--why", "g", "--why-not", "r",
                            "--evidence", "t", *self.steps, *shots)

    def test_no_pictures_yet_opens_a_draft_that_is_not_sent_for_review(self):
        code, out = self.open_pr()
        self.assertEqual((code, out["draft"], out["shots"]), (0, True, "owed"))
        self.assertIn("pr-shots", out["next"])
        self.assertIn("askwright", out["next"])
        create = [c for c in self.fake.calls if c[:2] == ("pr", "create")][0]
        self.assertIn("--draft", create)
        self.assertIn(grw_work.SHOTS_OWED, self.fake.pr_body)
        self.assertIn("stays a draft", self.fake.sent("issue", "comment")[-1])
        self.assertNotIn("How to verify", self.fake.sent("issue", "comment")[-1])  # steps wait for review
        row = self.row()
        self.assertEqual((row["state"], row["shots_owed"], len(row["verify_owed"])), ("running", "9", 2))
        self.assertNotIn("verify", row)
        code, out = self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")
        self.assertEqual(code, 2)
        self.assertIn("not ready for review", out["refused"][0])
        self.assertIn("askwright", out["refused"][1])
        self.assertNotIn(("pr", "view", "9", "-R", "o/r", "--json", "body"), self.fake.calls)  # the ledger already knows

    def test_pr_shots_marks_the_draft_ready_and_writes_the_held_steps(self):
        self.open_pr()
        code, out = self.run_grw("pr-shots", self.item, "--shots", "https://example.com/menu.gif")
        self.assertEqual((code, out["marked_ready"]), (0, True))
        self.assertFalse(self.fake.draft)
        self.assertNotIn(grw_work.SHOTS_OWED, self.fake.pr_body)
        self.assertEqual(self.fake.pr_body.count("## Screenshots"), 1)
        self.assertIn("1. Load the old save: the map opens", self.fake.sent("issue", "comment")[-1])
        row = self.row()
        self.assertNotIn("shots_owed", row)
        self.assertNotIn("verify_owed", row)
        self.assertEqual(row["verify"]["pr"], "9")
        self.assertEqual(out["next"], f"grw.py wait-human {self.item} --pr 9 --person <who>")
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")[0], 0)

    def test_a_repository_without_drafts_still_holds_the_pr_back(self):
        real = self.fake.run

        def no_drafts(*argv, stdin=None):
            if argv[:2] == ("pr", "create") and "--draft" in argv:
                raise grw_work.Refused(["gh pr failed: Draft pull requests are not supported in this repository."])
            return real(*argv, stdin=stdin)
        grw_work.gh = no_drafts
        code, out = self.open_pr()
        self.assertEqual((code, out["draft"]), (0, False))
        self.assertEqual(self.row()["shots_owed"], "9")
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")[0], 2)

    def test_a_visible_lane_cannot_skip_pictures(self):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        profile["lanes"]["bugs"] = {"kind": "ui"}
        path.write_text(json.dumps(profile), encoding="utf-8")
        code, out = self.open_pr("--no-shots", "only the layout code moved")
        self.assertEqual(code, 2)
        self.assertIn("refused on the visible lane 'bugs'", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])
        self.assertEqual(self.open_pr()[1]["draft"], True)  # it can still open the PR, as a draft
        self.assertEqual(self.run_grw("pr-shots", self.item, "--no-shots", "x")[0], 2)

    def test_both_flags_at_once_are_refused(self):
        self.assertEqual(self.open_pr("--shots", "https://example.com/a.png", "--no-shots", "x")[0], 2)

    def test_no_shots_puts_the_reason_in_the_pr(self):
        self.assertEqual(self.open_pr("--no-shots", "a refactor; nothing on screen changes")[0], 0)
        self.assertIn("## Screenshots\n\nNone: a refactor; nothing on screen changes", self.fake.pr_body)
        self.assertLess(self.fake.pr_body.index("Screenshots"), self.fake.pr_body.index(grw_work.MARKER))
        self.assertEqual(self.row()["no_shots"], "a refactor; nothing on screen changes")

    def test_shots_taken_after_the_work_go_inline_pinned_to_the_commit(self):
        self.commit("work", "ui.uss", when=2_000)
        tip = self.commit("shots", SHOT, when=3_000)
        code, _ = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 0)
        self.assertIn(f"![menu.gif](https://github.com/o/r/blob/{tip}/{SHOT}?raw=true)", self.fake.pr_body)
        row = self.row()
        self.assertEqual((row["shots"], row["shots_pr"]), ([SHOT], "9"))
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")[0], 0)
        self.assertNotIn(("pr", "view", "9", "-R", "o/r", "--json", "body"), self.fake.calls)  # issue-pr wrote them; no second look

    def test_shots_and_work_in_one_commit_count_as_after(self):
        self.commit("work and shots", "ui.uss", SHOT, when=2_000)
        self.assertEqual(self.open_pr("--shots", SHOT)[0], 0)

    def test_a_shot_not_on_the_branch_is_refused(self):
        self.commit("work", "ui.uss", when=2_000)
        (self.root / SHOT).parent.mkdir(parents=True)
        (self.root / SHOT).write_text("x", encoding="utf-8")  # on disk, never committed: its link would show nothing
        code, out = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 2)
        self.assertIn("not on the pushed branch", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])

    def test_a_shot_from_before_the_last_change_is_refused_unless_kept_with_a_reason(self):
        self.commit("shots", SHOT, when=2_000)
        self.commit("one more fix", "ui.uss", when=3_000)
        code, out = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 2)
        self.assertIn("before the last change", out["refused"][0])
        self.assertEqual(self.open_pr("--shots", SHOT, "--allow-stale", "the fix was a log line")[0], 0)
        self.assertEqual(self.row()["allow_stale"], {"why": "the fix was a log line", "files": [SHOT]})

    def test_the_pushed_branch_wins_over_the_local_one(self):
        self.commit("work", "ui.uss", when=2_000)
        self.git("update-ref", "refs/remotes/origin/b", "HEAD")  # pushed before the shots
        self.commit("shots", SHOT, when=3_000)
        code, out = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 2)
        self.assertIn("not on the pushed branch", out["refused"][0])

    def test_urls_are_linked_as_given_and_paths_with_spaces_are_quoted(self):
        tip = self.commit("work and shots", "ui.uss", "pr-media/g1/main menu.png", when=2_000)
        self.assertEqual(self.open_pr("--shots", "https://example.com/a.gif,pr-media/g1/main menu.png")[0], 0)
        self.assertIn("![a.gif](https://example.com/a.gif)", self.fake.pr_body)
        self.assertIn(f"blob/{tip}/pr-media/g1/main%20menu.png?raw=true", self.fake.pr_body)


class ReviewWithoutPictures(VerifyBase):
    """A PR opened another way reaches review only once its body shows pictures or says why not."""

    def setUp(self):
        super().setUp()
        self.fake.pr_body = f"Closes #1\n\n{grw_work.MARKER}\n"
        self.fake.draft = False
        self.run_grw("issue-verify", self.item, "--pr", "9", "--verify", "Open the menu: text is larger")

    def wait(self):
        return self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")

    def test_review_is_refused_until_pr_shots_writes_them(self):
        code, out = self.wait()
        self.assertEqual(code, 2)
        self.assertIn(f"grw.py pr-shots {self.item} --pr 9", out["refused"][0])
        self.assertEqual(grw_work.find_item(grw.Store(self.state).items(), self.item)["state"], "running")
        self.assertEqual(self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", "https://example.com/menu.gif")[0], 0)
        self.assertIn("![menu.gif](https://example.com/menu.gif)", self.fake.pr_body)
        self.assertEqual(self.wait()[0], 0)

    def test_pr_shots_replaces_its_section_in_place(self):
        self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", "https://example.com/old.gif")
        self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", "https://example.com/new.gif")
        self.assertEqual(self.fake.pr_body.count("## Screenshots"), 1)
        self.assertNotIn("old.gif", self.fake.pr_body)

    def test_a_picture_already_in_the_body_is_enough(self):
        self.fake.pr_body = "![before and after](https://example.com/ba.png)\n" + self.fake.pr_body
        self.assertEqual(self.wait()[0], 0)

    def test_marking_a_draft_ready_needs_pictures_first(self):
        self.fake.draft = True
        code, out = self.run_grw("issue-verify", self.item, "--pr", "9", "--verify", "Open the menu: text is larger", "--ready")
        self.assertEqual(code, 2)
        self.assertIn("pr-shots", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "ready"), [])


class SyncRaisesPictureItems(VerifyBase):
    """PRs already waiting on review get pictures too: pr-sync files one small item per PR that shows none."""

    def prs(self):
        return [{"number": 5, "body": "No pictures here", "html_url": "https://github.com/o/r/pull/5"},
                {"number": 6, "body": "![menu](https://example.com/m.gif)"},
                {"number": 7, "body": f"{grw_work.SHOTS_START}\n## Screenshots\n\nNone: tests only\n{grw_work.SHOTS_END}"}]

    def sync(self, items, config=None):
        store = grw.Store(self.state)
        return grw_work.pr_shot_items(store, items, config or {"repo": "o/r"}, {"issues": {"lane_bug": "bugs"}}, "o/r", self.prs())

    def test_one_item_per_pr_without_pictures_and_never_twice(self):
        items = []
        found = self.sync(items)
        self.assertEqual(len(found), 1)
        row = items[0]
        self.assertEqual((row["shots_of"], row["lane"], row["state"], row["shots_owed"]), (5, "bugs", "ready", "5"))
        self.assertEqual([c for c in self.fake.calls if c[:2] == ("pr", "ready")], [("pr", "ready", "5", "-R", "o/r", "--undo")])
        self.assertIn("pr-shots <id> --pr 5", row["title"])
        self.assertTrue(grw_work.owner_driven(row))
        self.assertEqual(self.sync(items), [])
        row["state"] = "dropped"  # a person said no: it is not raised again
        self.assertEqual(self.sync(items), [])

    def test_a_pr_already_a_draft_is_left_as_it_is(self):
        items = []
        prs = self.prs()
        prs[0]["draft"] = True  # held by something else, such as an askwright hold
        store = grw.Store(self.state)
        grw_work.pr_shot_items(store, items, {"repo": "o/r"}, {}, "o/r", prs)
        self.assertNotIn("shots_owed", items[0])
        self.assertEqual([c for c in self.fake.calls if c[:2] == ("pr", "ready")], [])

    def test_pr_shots_finishes_the_item_and_marks_the_pr_ready_again(self):
        store = grw.Store(self.state)
        items = store.items()
        self.sync(items)
        store.save_items(items)
        raised = [i for i in items if i.get("shots_of")][0]["id"]
        self.fake.pr_body, self.fake.draft = "No pictures here", True
        code, out = self.run_grw("pr-shots", raised, "--pr", "5", "--shots", "https://example.com/m.gif")
        self.assertEqual((code, out["marked_ready"]), (0, True))
        self.assertFalse(self.fake.draft)
        self.assertEqual(grw_work.find_item(grw.Store(self.state).items(), raised)["state"], "done")


if __name__ == "__main__":
    unittest.main()
