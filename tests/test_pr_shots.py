"""A PR with a visible change shows it: --shots uploaded into the PR body with gh --attach, checked against the branch.
One nobody sees says so: --no-shots and why. gh is faked; git is real."""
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

    def shot(self, name=SHOT, mtime=None):
        """A picture on disk, never committed: gh --attach uploads it."""
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"GIF89a " + name.encode())
        if mtime:
            os.utime(path, (mtime, mtime))
        return path

    def open_pr(self, *shots):
        return self.run_grw("issue-pr", self.item, "--branch", "b", "--title", "Bigger menu text", "--why", "g", "--why-not", "r",
                            "--evidence", "t", *self.steps, *shots)

    def test_no_pictures_yet_opens_a_draft_that_is_not_sent_for_review(self):
        self.commit("menu", "ui.uss", when=2_000)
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
        self.commit("menu", "ui.uss", when=2_000)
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
        self.commit("menu", "ui.uss", when=2_000)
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

    def code_change(self):
        self.commit("build settings", "build/settings.json", "src/input.py", when=2_000)

    def test_a_code_change_must_say_what_it_shows(self):
        self.code_change()
        code, out = self.open_pr()
        self.assertEqual(code, 2)
        for flag in ("--shots <files>", "--shots-later", "--no-shots"):
            self.assertIn(flag, out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])

    def test_a_change_nobody_sees_opens_ready_for_review_with_its_reason(self):
        self.code_change()
        code, out = self.open_pr("--no-shots", "build configuration only")
        self.assertEqual(code, 0)
        self.assertNotIn("draft", out)
        self.assertNotIn("--draft", [c for c in self.fake.calls if c[:2] == ("pr", "create")][0])
        self.assertIn("## Screenshots\n\nNone: build configuration only", self.fake.pr_body)
        self.assertNotIn(grw_work.SHOTS_OWED, self.fake.pr_body)
        row = self.row()
        self.assertEqual((row["state"], row["no_shots"]), ("waiting-on-human", "build configuration only"))
        self.assertNotIn("shots_owed", row)

    def test_a_code_change_that_shows_on_screen_opens_a_draft_with_shots_later(self):
        self.code_change()
        code, out = self.open_pr("--shots-later")
        self.assertEqual((code, out["draft"], out["shots"]), (0, True, "owed"))
        self.assertIn(grw_work.SHOTS_OWED, self.fake.pr_body)
        self.assertEqual(self.row()["shots_owed"], "9")

    def test_no_shots_is_refused_when_a_changed_file_is_visible(self):
        self.commit("menu", "ui.uss", "build.py", when=2_000)
        code, out = self.open_pr("--no-shots", "only build settings")
        self.assertEqual(code, 2)
        self.assertIn("these changed files are visible (ui.uss)", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])

    def test_visible_paths_in_the_profile_add_to_the_defaults(self):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        profile["visible_paths"] = ["src/ui/*"]
        path.write_text(json.dumps(profile), encoding="utf-8")
        self.commit("menu code", "src/ui/menu.py", when=2_000)
        code, out = self.open_pr("--no-shots", "only code")
        self.assertEqual(code, 2)
        self.assertIn("these changed files are visible (src/ui/menu.py)", out["refused"][0])
        self.assertEqual(self.open_pr()[1]["draft"], True)
        self.assertEqual(grw_work.visible_files(profile, ["a/ui.uss", "a/build.py"]), ["a/ui.uss"])

    def test_a_draft_that_never_owed_pictures_is_released_with_its_reason(self):
        self.code_change()
        self.open_pr("--shots-later")  # drafted for pictures that the change never owed
        self.fake.pr_files = ["build/settings.json", "src/input.py"]
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")[0], 2)
        code, out = self.run_grw("pr-shots", self.item, "--pr", "9", "--no-shots", "build configuration only")
        self.assertEqual((code, out["marked_ready"]), (0, True))
        self.assertFalse(self.fake.draft)
        self.assertIn("None: build configuration only", self.fake.pr_body)
        self.assertIn("1. Load the old save: the map opens", self.fake.sent("issue", "comment")[-1])
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")[0], 0)

    def test_two_answers_at_once_are_refused(self):
        self.assertEqual(self.open_pr("--shots", "https://example.com/a.png", "--no-shots", "x")[0], 2)
        self.assertEqual(self.open_pr("--shots-later", "--no-shots", "x")[0], 2)

    def test_no_shots_puts_the_reason_in_the_pr(self):
        self.assertEqual(self.open_pr("--no-shots", "a refactor; nothing on screen changes")[0], 0)
        self.assertIn("## Screenshots\n\nNone: a refactor; nothing on screen changes", self.fake.pr_body)
        self.assertLess(self.fake.pr_body.index("Screenshots"), self.fake.pr_body.index(grw_work.MARKER))
        self.assertEqual(self.row()["no_shots"], "a refactor; nothing on screen changes")

    def test_shots_taken_after_the_work_are_uploaded_inline_and_never_committed(self):
        self.commit("work", "ui.uss", when=2_000)
        self.shot()
        code, _ = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 0)
        create = [c for c in self.fake.calls if c[:2] == ("pr", "create")][0]
        self.assertEqual(create[-2:], ("--attach", "1-menu.gif"))
        self.assertEqual(self.fake.uploaded, [("1-menu.gif", b"GIF89a " + SHOT.encode())])
        self.assertIn("![menu.gif](https://github.com/user-attachments/assets/1-menu.gif)", self.fake.pr_body)
        self.assertLess(self.fake.pr_body.index("user-attachments"), self.fake.pr_body.index(grw_work.SHOTS_END))
        self.assertNotIn(SHOT, self.git("ls-files"))  # the picture stays out of the branch
        row = self.row()
        self.assertEqual((row["shots"], row["shots_pr"]), ([SHOT], "9"))
        self.assertEqual(self.run_grw("wait-human", self.item, "--pr", "9", "--person", "pat")[0], 0)
        self.assertNotIn(("pr", "view", "9", "-R", "o/r", "--json", "body"), self.fake.calls)  # issue-pr wrote them; no second look

    def test_a_missing_shot_is_refused_even_with_allow_stale(self):
        self.commit("work", "ui.uss", when=2_000)
        code, out = self.open_pr("--shots", SHOT, "--allow-stale", "x")
        self.assertEqual(code, 2)
        self.assertIn("shot not found", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])

    def test_a_shot_from_before_the_last_change_is_refused_unless_kept_with_a_reason(self):
        self.shot(mtime=2_000)
        self.commit("one more fix", "ui.uss", when=3_000)
        code, out = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 2)
        self.assertIn("before the last commit", out["refused"][0])
        self.assertEqual(self.open_pr("--shots", SHOT, "--allow-stale", "the fix was a log line")[0], 0)
        self.assertEqual(self.row()["allow_stale"], {"why": "the fix was a log line", "files": [SHOT]})

    def test_a_gh_without_attach_is_refused_with_the_upgrade(self):
        self.shot()
        self.fake.version = "gh version 2.96.0 (2026-07-02)\n"
        code, out = self.open_pr("--shots", SHOT)
        self.assertEqual(code, 2)
        self.assertIn("gh 2.96.0 cannot upload pictures: upgrade gh to 2.99.0 or newer", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "create"), [])
        self.assertEqual(self.open_pr("--shots", "https://example.com/a.gif")[0], 0)  # a URL needs no upload

    def test_urls_are_linked_as_given_and_odd_names_are_staged(self):
        self.shot("pr-media/g1/main menu (v2).png")
        outside = self.shot("../elsewhere/shot.png")
        self.assertEqual(self.open_pr("--shots", f"https://example.com/a.gif,pr-media/g1/main menu (v2).png,{outside}")[0], 0)
        self.assertIn("![a.gif](https://example.com/a.gif)", self.fake.pr_body)
        self.assertIn("![main menu (v2).png](https://github.com/user-attachments/assets/1-main-menu--v2-.png)", self.fake.pr_body)
        self.assertIn("![shot.png](https://github.com/user-attachments/assets/2-shot.png)", self.fake.pr_body)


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

    def test_pr_shots_uploads_a_local_file_into_its_section(self):
        path = self.root / "after fix.gif"
        path.write_bytes(b"GIF89a")
        self.assertEqual(self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", str(path))[0], 0)
        edit = [c for c in self.fake.calls if c[:2] == ("pr", "edit")][-1]
        self.assertEqual(edit[-2:], ("--attach", "1-after-fix.gif"))
        self.assertIn("![after fix.gif](https://github.com/user-attachments/assets/1-after-fix.gif)\n" + grw_work.SHOTS_END,
                      self.fake.pr_body)

    def test_pr_shots_replaces_its_section_in_place(self):
        self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", "https://example.com/old.gif")
        self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", "https://example.com/new.gif")
        self.assertEqual(self.fake.pr_body.count("## Screenshots"), 1)
        self.assertNotIn("old.gif", self.fake.pr_body)

    def test_a_pr_nobody_sees_goes_to_review_once_it_says_so(self):
        self.fake.pr_files = ["src/build.py", "build/settings.json"]
        code, out = self.wait()
        self.assertEqual(code, 2)
        self.assertIn("--no-shots", out["refused"][0])
        self.assertEqual(self.run_grw("pr-shots", self.item, "--pr", "9", "--no-shots", "build configuration only")[0], 0)
        self.assertFalse(self.fake.draft)
        self.assertEqual(self.wait()[0], 0)

    def test_pr_shots_refuses_a_code_change_that_does_not_say_what_it_shows(self):
        self.fake.pr_files = ["src/menu.py"]
        code, out = self.run_grw("pr-shots", self.item, "--pr", "9")
        self.assertEqual(code, 2)
        self.assertIn("--shots-later", out["refused"][0])
        self.assertEqual(self.fake.sent("pr", "edit"), [])

    def test_shots_later_drafts_a_pr_in_review_until_its_pictures_arrive(self):
        self.fake.pr_files = ["src/menu.py"]
        code, out = self.run_grw("pr-shots", self.item, "--pr", "9", "--shots-later")
        self.assertEqual((code, out["draft"]), (0, True))
        self.assertTrue(self.fake.draft)
        self.assertIn(grw_work.SHOTS_OWED, self.fake.pr_body)
        self.assertEqual(self.wait()[0], 2)
        code, out = self.run_grw("pr-shots", self.item, "--pr", "9", "--shots", "https://example.com/menu.gif")
        self.assertEqual((code, out["marked_ready"]), (0, True))
        self.assertFalse(self.fake.draft)
        self.assertEqual(self.wait()[0], 0)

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

    def test_a_pr_that_is_not_plainly_visible_is_asked_about_and_stays_in_review(self):
        self.fake.pr_files = ["src/build.py"]
        items = []
        self.assertEqual(len(self.sync(items)), 1)
        self.assertIn("Say what PR #5 shows", items[0]["title"])
        self.assertIn("--no-shots", items[0]["title"])
        self.assertNotIn("shots_owed", items[0])
        self.assertEqual([c for c in self.fake.calls if c[:2] == ("pr", "ready")], [])
        self.assertEqual(self.sync(items), [])

    def test_a_draft_still_owing_pictures_is_asked_for_them_once_its_session_let_go(self):
        store, items = grw.Store(self.state), grw.Store(self.state).items()
        mine = grw_work.find_item(items, self.item)
        mine["pr"] = "8"
        owed = [{"number": 8, "draft": True, "body": grw_work.owed_block(), "html_url": "https://github.com/o/r/pull/8"}]
        self.assertEqual(mine["state"], "running")  # the session that opened the draft is still on it
        self.assertEqual(grw_work.pr_shot_items(store, items, {"repo": "o/r"}, {}, "o/r", owed), [])
        mine["state"] = "waiting-on-human"
        found = grw_work.pr_shot_items(store, items, {"repo": "o/r"}, {}, "o/r", owed)
        self.assertEqual(len(found), 1)
        row = grw_work.find_item(items, found[0])
        self.assertEqual((row["shots_of"], row["state"]), (8, "ready"))
        self.assertIn("still owes its pictures", row["title"])
        self.assertIn("--no-shots", row["title"])
        self.assertEqual([c for c in self.fake.calls if c[:2] == ("pr", "ready")], [])
        self.assertEqual(grw_work.pr_shot_items(store, items, {"repo": "o/r"}, {}, "o/r", owed), [])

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
