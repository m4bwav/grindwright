"""Ready-for-acceptance labels: open issues whose referencing PRs all merged. gh is faked."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grw  # noqa: E402
import grw_work  # noqa: E402
from test_crew import Base, FakeGh, issue  # noqa: E402


class AcceptanceGh(FakeGh):
    def __init__(self):
        super().__init__()
        self.closed_prs, self.timeline, self.compares, self.pages_asked = [], {}, {}, []

    def api(self, *argv):
        path = argv[0]
        self.pages_asked.append(path)
        if "/compare/" in path:
            return self.compares.get(path.rsplit("...", 1)[-1], {"status": "diverged"})
        if path.endswith("repos/o/r"):
            return {"default_branch": "main"}
        if "/pulls?state=closed" in path:
            return self.closed_prs
        if "/issues?state=open" in path and "page=" in path:
            page = int(path.rsplit("page=", 1)[1])
            return self.issues[(page - 1) * 100:page * 100]
        if "/pulls/" in path and ("/comments?" in path or "/reviews?" in path):
            return []
        if "/timeline" in path:
            return self.timeline.get(int(path.split("/issues/")[1].split("/")[0]), [])
        return super().api(*argv)

    graphql_fails = False

    def run(self, *argv, stdin=None):
        if argv[:2] == ("api", "user"):
            return '{"login": "agent"}'
        if argv[:2] in (("issue", "view"), ("pr", "view")) and "id" in argv:
            self.calls.append(argv)
            self.stdin.append(stdin)
            return json.dumps({"id": f"{argv[0]}-node-{argv[2]}"})
        if argv[:2] == ("api", "graphql") and self.graphql_fails:
            self.calls.append(argv)
            raise grw_work.Refused(["gh api failed: Resource not accessible by integration"])
        return super().run(*argv, stdin=stdin)

    def links(self):
        return [c for c in self.calls if c[:2] == ("api", "graphql")]

    def edits(self):
        return [c for c in self.calls if c[:2] == ("issue", "edit")]

    def comments_posted(self):
        return [c for c in self.calls if c[:2] == ("issue", "comment")]


def pr(number, body, merged=True, base=None, sha=None):
    row = {"number": number, "title": f"Change {number}", "body": body, "merged_at": "2026-01-02T00:00:00Z" if merged else None}
    if base:
        row.update({"base": {"ref": base}, "merge_commit_sha": sha})
    return row


def cross_ref(number, state, merged=False, repo="o/r", body=""):
    return {"event": "cross-referenced", "source": {"type": "issue", "issue": {
        "number": number, "state": state, "repository": {"full_name": repo}, "title": f"Change {number}", "body": body,
        "pull_request": {"merged_at": "2026-01-02T00:00:00Z" if merged else None}}}}


class Acceptance(Base):
    profile_extra = {"work": {"issues": {"repo": "o/r", "lane_bug": "bugs", "lane_feature": "features",
                                         "acceptance": {"enabled": True}}}}

    def setUp(self):
        super().setUp()
        self.fake = AcceptanceGh()
        for name, fn in (("gh", self.fake.run), ("gh_json", self.fake.api)):
            self.addCleanup(setattr, grw_work, name, getattr(grw_work, name))
            setattr(grw_work, name, fn)

    def set_acceptance(self, **block):
        path = self.state / "profile.json"
        profile = json.loads(path.read_text(encoding="utf-8"))
        profile["work"]["issues"]["acceptance"] = block
        path.write_text(json.dumps(profile), encoding="utf-8")

    def accept(self, *flags):
        code, out = self.run_grw("issue-acceptance", *flags)
        self.assertEqual(code, 0, out)
        return out

    def tracked(self):
        return {i["issue"]: i for i in grw.Store(self.state).items() if i.get("issue")}

    def test_an_issue_waiting_for_acceptance_is_not_taken(self):
        self.fake.issues = [issue(1, "Crash", ("bug",)), issue(2, "Hang", ("bug", "ready for acceptance"))]
        self.run_grw("issue-sync")
        self.assertEqual(list(self.tracked()), [1])

    def test_the_label_holds_a_known_issue_and_taking_it_off_sends_it_back_to_triage(self):
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.run_grw("issue-sync")
        item = self.tracked()[1]["id"]
        self.run_grw("issue-accept", item)
        self.fake.issues = [issue(1, "Crash", ("bug", "ready for acceptance"))]
        self.assertEqual(self.run_grw("issue-sync")[1]["held"], [item])
        row = self.tracked()[1]
        self.assertEqual(row["state"], "waiting-on-human")
        self.assertIn("check the merged work", row["waits_for"])
        self.assertEqual(self.run_grw("claim", item)[0], 2)
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.assertEqual(self.run_grw("issue-sync")[1]["released"], [item])
        row = self.tracked()[1]
        self.assertEqual((row["state"], row["triaged"]), ("ready", False))
        self.assertNotIn("held_for_acceptance", row)

    def test_the_label_is_ignored_while_acceptance_is_off(self):
        self.set_acceptance(enabled=False)
        self.fake.issues = [issue(2, "Hang", ("bug", "ready for acceptance"))]
        self.run_grw("issue-sync")
        self.assertEqual(list(self.tracked()), [2])

    def test_sync_reads_every_page_of_open_issues(self):
        self.fake.issues = [issue(n, f"Bug {n}", ("bug",)) for n in range(1, 102)]
        self.run_grw("issue-sync")
        self.assertIn(101, self.tracked())

    def test_default_is_off(self):
        self.assertFalse(grw_work.acceptance({})["enabled"])
        self.assertFalse(grw_work.acceptance({"repo": "o/r"})["enabled"])
        self.set_acceptance()
        self.fake.issues = [issue(1, "Crash")]
        self.fake.closed_prs = [pr(5, "Refs #1")]
        self.assertNotIn("acceptance", self.run_grw("issue-sync")[1])
        self.assertEqual(self.run_grw("issue-acceptance")[0], 2)
        self.assertEqual(self.fake.edits(), [])

    def test_merged_and_nothing_open_is_labelled_with_one_comment(self):
        self.fake.issues = [issue(1, "Crash")]
        self.fake.closed_prs = [pr(5, "Refs #1"), pr(6, "Part two of #1")]
        out = self.accept()
        self.assertEqual(out["ready"], [{"issue": 1, "merged": ["#5", "#6"]}])
        self.assertEqual(out["labelled"], [1])
        self.assertIn(("label", "create", "ready for acceptance"), [c[:3] for c in self.fake.calls])
        self.assertNotIn("--force", next(c for c in self.fake.calls if c[:2] == ("label", "create")))
        self.assertEqual(self.fake.edits(), [("issue", "edit", "1", "-R", "o/r", "--add-label", "ready for acceptance")])
        self.assertEqual(len(self.fake.comments_posted()), 1)
        self.assertIn("#5, #6", self.fake.stdin[-1])
        self.assertFalse(any(c[:2] == ("issue", "close") or "--remove-label" in c for c in self.fake.calls))

    def test_label_name_and_comment_come_from_the_profile(self):
        self.set_acceptance(enabled=True, label="to verify", comment=False)
        self.fake.issues = [issue(1, "Crash")]
        self.fake.closed_prs = [pr(5, "Closes #1")]
        self.assertEqual(self.accept()["labelled"], [1])
        self.assertEqual(self.fake.edits()[0][-1], "to verify")
        self.assertEqual(self.fake.comments_posted(), [])

    def test_any_open_pr_disqualifies(self):
        self.fake.issues = [issue(1, "Crash"), issue(2, "Hang")]
        self.fake.closed_prs = [pr(5, "Refs #1"), pr(6, "Refs #2")]
        self.fake.open_prs = [{"number": 7, "title": "Rest of #1", "body": ""}]
        self.fake.timeline = {2: [cross_ref(8, "open")]}  # named only in a comment, so only the timeline knows
        out = self.accept()
        self.assertEqual((out["ready"], out["labelled"]), ([], []))
        self.assertEqual(out["open_pr"], [{"issue": 1, "open": ["#7"]}, {"issue": 2, "open": ["#8"]}])
        self.assertEqual(self.fake.edits(), [])

    def test_no_merged_pr_disqualifies(self):
        self.fake.issues = [issue(1, "Crash"), issue(2, "Hang")]
        self.fake.closed_prs = [pr(5, "Refs #1", merged=False), pr(6, "Refs #21")]
        out = self.accept()
        self.assertEqual((out["ready"], out["labelled"], out["open_pr"]), ([], [], []))
        self.assertEqual(self.fake.calls, [])

    def test_timeline_adds_other_repositories_and_never_relabels_an_open_one(self):
        self.fake.issues = [issue(1, "Crash")]
        self.fake.closed_prs = [pr(5, "Refs #1")]
        tools = cross_ref(3, "closed", merged=True, repo="o/tools", body="Closes o/r#1")
        self.fake.timeline = {1: [cross_ref(5, "open"), tools]}
        self.assertEqual(self.accept()["open_pr"], [{"issue": 1, "open": ["#5"]}])
        self.fake.timeline = {1: [tools]}
        self.assertEqual(self.accept()["ready"], [{"issue": 1, "merged": ["#5", "o/tools#3"]}])

    def test_a_merged_pr_that_only_mentions_the_issue_does_not_count(self):
        self.fake.issues = [issue(1, "Crash"), issue(2, "Door art")]
        self.fake.closed_prs = [pr(5, "Closes #1\n\nNo door art yet (#2), so nothing draws.")]
        self.fake.timeline = {2: [cross_ref(5, "closed", merged=True, body="No door art yet (#2), so nothing draws.")]}
        out = self.accept()
        self.assertEqual(out["ready"], [{"issue": 1, "merged": ["#5"]}])
        self.assertEqual(out["labelled"], [1])

    def test_claim_words_titles_and_plain_mentions(self):
        claims = grw_work.claims_issue
        for body in ("Closes #7", "fixes #7", "Resolved #7", "Refs #7", "Part of #7", "Part 2 of #7", "closes o/r#7",
                     "References: #7", "Moves #7 to ready for acceptance"):
            self.assertTrue(claims({"title": "", "body": body}, 7), body)
        self.assertTrue(claims({"title": "Herds shelter in snow (#7)", "body": ""}, 7))
        for body in ("See #7 for the art.", "Follow-up: #7", "Closes #70", "Closes #17", "Depends on #7"):
            self.assertFalse(claims({"title": "", "body": body}, 7), body)
        self.assertFalse(claims({"title": "Bump o/r#7", "body": ""}, 7))

    def test_only_a_claim_on_the_whole_issue_finishes_it(self):
        finishes = grw_work.finishes_issue
        for body in ("Closes #7", "Refs #7", "Moves #7 to ready for acceptance", "Part of #6. Moves #7 to ready for acceptance."):
            self.assertTrue(finishes({"title": "", "body": body}, 7), body)
        self.assertTrue(finishes({"title": "Herds shelter in snow (#7)", "body": ""}, 7))
        for body in ("Part of #7", "Part 2 of #7", "Closes #8 (part of #7)", "See #7"):
            self.assertFalse(finishes({"title": "", "body": body}, 7), body)
        self.assertFalse(finishes({"title": "Tests for #6 and #7", "body": "Moves #6 to ready for acceptance. Part of #7."}, 7))

    def test_merged_parts_alone_never_label_the_issue(self):
        self.fake.issues = [issue(1, "Strips"), issue(2, "Tracking")]
        self.fake.closed_prs = [pr(5, "Part of #1. The skill changes; the strips are left for #1."), pr(6, "Closes #9 (part of #2)")]
        out = self.accept()
        self.assertEqual((out["ready"], out["labelled"], out["parts_only"]), ([], [], [1, 2]))
        self.assertEqual(self.fake.edits(), [])
        self.fake.closed_prs.append(pr(7, "Moves #1 to ready for acceptance"))
        out = self.accept()
        self.assertEqual(out["ready"], [{"issue": 1, "merged": ["#5", "#7"]}])

    def test_an_item_finished_by_a_closed_issue_comes_back_when_the_issue_is_open(self):
        self.set_acceptance(enabled=False)
        self.fake.issues = [issue(1, "Crash", ("bug",)), issue(2, "Hang", ("bug",))]
        self.run_grw("issue-sync")
        first, second = self.tracked()[1]["id"], self.tracked()[2]["id"]
        self.fake.issues = [issue(2, "Hang", ("bug",))]
        self.assertEqual(self.run_grw("issue-sync")[1]["closed"], [first])
        self.assertEqual(self.tracked()[1]["state"], "done")
        self.run_grw("done", second, "--evidence", "fixed", "--oracle", "tests")
        self.fake.issues = [issue(1, "Crash", ("bug",)), issue(2, "Hang", ("bug",))]
        self.assertEqual(self.run_grw("issue-sync")[1]["revived"], [first])
        row = self.tracked()[1]
        self.assertEqual((row["state"], row["triaged"]), ("ready", False))
        self.assertNotIn("evidence", row)
        self.assertIn("was done: issue closed on GitHub", row["checkpoints"][-1]["note"])
        self.assertEqual(self.tracked()[2]["state"], "done")

    def test_a_revived_item_with_the_label_waits_for_the_owner(self):
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.run_grw("issue-sync")
        item = self.tracked()[1]["id"]
        self.fake.issues = []
        self.run_grw("issue-sync")
        self.fake.issues = [issue(1, "Crash", ("bug", "ready for acceptance"))]
        out = self.run_grw("issue-sync")[1]
        self.assertEqual((out["revived"], out["held"]), ([item], [item]))
        self.assertEqual(self.tracked()[1]["state"], "waiting-on-human")

    def test_human_only_and_skip_labels_are_left_alone(self):
        self.fake.issues = [issue(1, "Crash", ("bug", "needs-human")), issue(2, "Hang", ("bug", "wontfix"))]
        self.fake.closed_prs = [pr(5, "Refs #1"), pr(6, "Refs #2")]
        self.assertEqual(self.accept()["ready"], [])
        self.assertEqual(self.fake.calls, [])

    def test_already_labelled_gets_nothing(self):
        self.fake.issues = [issue(1, "Crash", ("bug", "Ready for acceptance"))]
        self.fake.closed_prs = [pr(5, "Refs #1")]
        self.assertEqual(self.accept()["ready"], [])
        self.assertEqual(self.fake.calls, [])

    def test_dry_run_changes_nothing_even_when_off(self):
        self.set_acceptance()
        self.fake.issues = [issue(1, "Crash")]
        self.run_grw("issue-sync")
        before = (self.state / "ledger.jsonl").read_bytes()
        self.fake.closed_prs = [pr(5, "Refs #1")]
        out = self.accept("--dry-run")
        self.assertEqual((out["ready"], out["labelled"], out["dry_run"]), ([{"issue": 1, "merged": ["#5"]}], [], True))
        self.assertEqual(self.fake.calls, [])
        self.assertEqual((self.state / "ledger.jsonl").read_bytes(), before)

    def test_sync_labels_and_records_a_ledger_event(self):
        self.fake.issues = [issue(1, "Crash")]
        item = self.run_grw("issue-sync")[1]["new"][0]
        self.fake.closed_prs = [pr(5, "Closes #1")]
        self.assertEqual(self.run_grw("issue-sync")[1]["acceptance"]["labelled"], [1])
        row = grw_work.find_item(grw.Store(self.state).items(), item)
        self.assertEqual((row["acceptance"]["label"], row["acceptance"]["prs"]), ("ready for acceptance", ["#5"]))
        events = [e for e in grw.Store(self.state).events() if e["type"] == "acceptance"]
        self.assertEqual([(e["id"], e["issue"]) for e in events], [(item, 1)])
        self.fake.issues = [issue(1, "Crash", ("bug", "ready for acceptance"))]
        self.assertEqual(self.run_grw("issue-sync")[1]["acceptance"]["labelled"], [])
        self.assertEqual(len(self.fake.comments_posted()), 1)

    def test_a_pr_merged_into_a_stacked_branch_waits_for_the_default_branch(self):
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.fake.closed_prs = [pr(5, "Closes #1", base="feat/stack", sha="abc")]
        out = self.accept("--dry-run")
        self.assertEqual(out["ready"], [])
        self.assertEqual(out["not_on_default"], [{"issue": 1, "merged_into_another_branch": ["#5"]}])
        self.fake.compares["abc"] = {"status": "behind"}
        self.assertEqual([r["issue"] for r in self.accept("--dry-run")["ready"]], [1])

    def test_open_issues_and_closed_prs_are_read_page_by_page(self):
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.fake.closed_prs = [pr(5, "Closes #1")]
        self.accept("--dry-run")
        self.assertTrue(any("issues?state=open" in p and "page=1" in p for p in self.fake.pages_asked))
        self.assertTrue(any("pulls?state=closed" in p and "page=1" in p for p in self.fake.pages_asked))

    def test_with_acceptance_on_the_pr_only_references_the_issue(self):
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.run_grw("issue-sync")
        item = next(i["id"] for i in grw.Store(self.state).items() if i.get("issue") == 1)
        self.run_grw("issue-accept", item)
        self.run_grw("issue-pr", item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t", "--verify", "Load the old save: the map opens")
        body = next(s for c, s in zip(self.fake.calls, self.fake.stdin) if c[:2] == ("pr", "create"))
        self.assertTrue(body.startswith("Moves #1 to ready for acceptance"), body[:40])
        self.assertNotIn("Closes #1", body)

    def open_linked_pr(self, *flags, enabled=True):
        self.set_acceptance(enabled=enabled)
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.run_grw("issue-sync")
        item = next(i["id"] for i in grw.Store(self.state).items() if i.get("issue") == 1)
        self.run_grw("issue-accept", item)
        return self.run_grw("issue-pr", item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t",
                            "--verify", "Load the old save: the map opens", *flags)

    def test_with_acceptance_the_pr_is_listed_in_the_issue_development_section(self):
        code, out = self.open_linked_pr()
        self.assertEqual((code, out["development"]), (0, "linked"), out)
        (call,) = self.fake.links()
        self.assertIn("addCloseIssueReferences", " ".join(call))
        self.assertIn("issue=issue-node-1", call)
        self.assertIn("prs[]=pr-node-9", call)
        body = next(s for c, s in zip(self.fake.calls, self.fake.stdin) if c[:2] == ("pr", "create"))
        self.assertNotIn("Closes #1", body)

    def test_without_acceptance_the_closing_keyword_links_a_pr_into_the_default_branch(self):
        code, out = self.open_linked_pr(enabled=False)
        self.assertEqual(code, 0, out)
        self.assertNotIn("development", out)
        self.assertFalse(self.fake.links())
        body = next(s for c, s in zip(self.fake.calls, self.fake.stdin) if c[:2] == ("pr", "create"))
        self.assertTrue(body.startswith("Closes #1"), body[:40])

    def test_without_acceptance_a_pr_into_another_branch_is_linked_by_hand(self):
        code, out = self.open_linked_pr("--base", "release", enabled=False)
        self.assertEqual((code, out["development"]), (0, "linked"), out)
        self.assertEqual(len(self.fake.links()), 1)

    def test_a_failed_link_still_opens_the_pr_and_says_why(self):
        self.fake.graphql_fails = True
        code, out = self.open_linked_pr()
        self.assertEqual(code, 0, out)
        self.assertTrue(out["pr"].endswith("/pull/9"))
        self.assertIn("not linked", out["development"])
        self.assertIn("Resource not accessible", out["development"])
        item = next(i for i in grw.Store(self.state).items() if i.get("issue") == 1)
        self.assertEqual((item["state"], item["pr"]), ("waiting-on-human", "9"))

    def open_agent_pr(self, number, body):
        return {"number": number, "title": f"Change {number}", "body": body, "user": {"login": "agent"},
                "head": {"ref": f"branch-{number}", "sha": f"h{number}"}, "base": {"ref": "main"}, "updated_at": "2026-01-02T00:00:00Z"}

    def test_pr_sync_lists_every_claimed_issue_in_development_once(self):
        self.fake.open_prs = [self.open_agent_pr(7, "*From an agent.*\nMoves #3 to ready for acceptance. Moves #4 to ready for acceptance.\n\n"
                                                    "Part of #6. Follow-up #5 is named in passing, and o/other#8 is another repository.")]
        code, out = self.run_grw("pr-sync")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["development"], {"7": {"3": "linked", "4": "linked", "6": "linked"}})
        linked = [next(a for a in call if a.startswith("issue=")) for call in self.fake.links()]
        self.assertEqual(linked, ["issue=issue-node-3", "issue=issue-node-4", "issue=issue-node-6"])
        self.assertTrue(all("prs[]=pr-node-7" in call for call in self.fake.links()))
        code, out = self.run_grw("pr-sync", "--full")
        self.assertEqual((code, out["development"]), (0, {}), out)
        self.assertEqual(len(self.fake.links()), 3)

    def test_pr_sync_does_not_link_again_what_issue_pr_linked(self):
        code, out = self.open_linked_pr()
        self.assertEqual((code, out["development"]), (0, "linked"), out)
        self.fake.open_prs = [self.open_agent_pr(9, "Moves #1 to ready for acceptance")]
        code, out = self.run_grw("pr-sync")
        self.assertEqual((code, out["development"]), (0, {}), out)
        self.assertEqual(len(self.fake.links()), 1)

    def test_pr_sync_tries_a_failed_link_again(self):
        self.fake.open_prs = [self.open_agent_pr(7, "Moves #3 to ready for acceptance")]
        self.fake.graphql_fails = True
        out = self.run_grw("pr-sync")[1]
        self.assertIn("not linked", out["development"]["7"]["3"])
        self.fake.graphql_fails = False
        self.assertEqual(self.run_grw("pr-sync")[1]["development"], {"7": {"3": "linked"}})

    def test_pr_sync_leaves_other_authors_prs_alone(self):
        self.fake.open_prs = [dict(self.open_agent_pr(7, "Moves #3 to ready for acceptance"), user={"login": "someone"})]
        self.assertEqual(self.run_grw("pr-sync")[1]["development"], {})
        self.assertFalse(self.fake.links())

    def test_claimed_issues_reads_keywords_not_mentions(self):
        body = "Closes #1, refs #2. Part 2 of #3; see #4. Moves #1 to ready for acceptance. o/r#5"
        self.assertEqual(grw_work.claimed_issues(body), [1, 2, 3])

    def git(self, *argv):
        import subprocess
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True, capture_output=True)

    def test_a_closing_keyword_in_a_commit_refuses_the_pr(self):
        self.git("init", "-q", "-b", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "base")
        self.git("checkout", "-q", "-b", "b")
        self.git("commit", "-q", "--allow-empty", "-m", "Fix the crash", "-m", "Fixes #1.")
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.run_grw("issue-sync")
        item = next(i["id"] for i in grw.Store(self.state).items() if i.get("issue") == 1)
        self.run_grw("issue-accept", item)
        argv = ("issue-pr", item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t", "--verify", "Load the old save: the map opens")
        code, out = self.run_grw(*argv)
        self.assertEqual(code, 2, out)
        self.assertIn("Fixes #1", " ".join(out["refused"]))
        self.assertFalse([c for c in self.fake.calls if c[:2] == ("pr", "create")])
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", "Fix the crash", "-m", "Moves #1 to ready for acceptance.")
        self.assertEqual(self.run_grw(*argv)[0], 0)

    def test_issue_close_labels_instead_of_closing(self):
        self.fake.issues = [issue(1, "Crash")]
        item = self.run_grw("issue-sync")[1]["new"][0]
        self.run_grw("issue-accept", item)
        self.run_grw("claim", item)
        self.run_grw("issue-pr", item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t", "--verify", "Load the old save: the map opens")
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.assertEqual(self.run_grw("issue-sync")[1]["closeout"], [item])
        code, out = self.run_grw("issue-close", item, "--evidence", "all three steps play")
        self.assertEqual((code, out["labelled"]), (0, 1))
        self.assertFalse(any(c[:2] == ("issue", "close") for c in self.fake.calls))
        self.assertEqual(grw_work.find_item(grw.Store(self.state).items(), item)["state"], "done")

    def test_a_waiting_item_whose_issue_gets_the_label_waits_for_the_owner(self):
        self.fake.issues = [issue(1, "Crash")]
        item = self.run_grw("issue-sync")[1]["new"][0]
        self.run_grw("issue-accept", item)
        self.run_grw("claim", item)
        self.run_grw("issue-pr", item, "--no-shots", "no visible change", "--branch", "b", "--title", "Fix crash", "--why", "g", "--why-not", "r", "--evidence", "t", "--verify", "Load the old save: the map opens")
        self.fake.pulls[9] = {"merged_at": "2026-01-02T00:00:00Z"}
        self.fake.issues = [issue(1, "Crash", ("bug", "ready for acceptance"))]
        report = self.run_grw("issue-sync")[1]
        self.assertEqual((report["closeout"], report["held"]), ([], [item]))
        self.assertIn("check the merged work", self.tracked()[1]["waits_for"])
        self.assertEqual(self.run_grw("issue-sync")[1]["held"], [])



HOW = "on the test machine's editor, per the project's testing doc"


class AcceptanceTests(Acceptance):
    """Issues waiting for acceptance get a test item, ranked last; issue-tested labels a pass and never closes."""

    def setUp(self):
        super().setUp()
        self.set_acceptance(enabled=True, test={"how": HOW})

    def items_now(self):
        return {i["accept_test_of"]: i for i in grw.Store(self.state).items() if i.get("accept_test_of")}

    def waiting(self, *more):
        self.fake.issues = [issue(1, "Crash", ("bug", "ready for acceptance", *more))]
        return self.run_grw("issue-sync")[1]

    def test_an_issue_waiting_for_acceptance_gets_one_test_item_that_says_how_to_test(self):
        report = self.waiting()
        item = self.items_now()[1]
        self.assertEqual(report["acceptance_tests"]["new"], [item["id"]])
        self.assertIn(HOW, item["goal"])
        self.assertNotIn("issue", item)  # the issue's own item stays the one sync tracks
        self.assertEqual(self.run_grw("issue-sync")[1]["acceptance_tests"]["new"], [])

    def test_nothing_is_tested_without_how_or_with_the_tested_label_or_a_human_only_label(self):
        self.set_acceptance(enabled=True, test={"label": "tested live"})
        self.assertNotIn("acceptance_tests", self.waiting())
        self.set_acceptance(enabled=True, test={"how": HOW})
        self.waiting("tested live")
        self.waiting("needs-human")
        self.assertEqual(self.items_now(), {})

    def test_an_issue_labelled_in_this_sync_is_tested_too(self):
        self.fake.issues = [issue(1, "Crash")]
        self.fake.closed_prs = [pr(5, "Moves #1 to ready for acceptance")]
        report = self.run_grw("issue-sync")[1]
        self.assertEqual(report["acceptance"]["labelled"], [1])
        self.assertEqual(list(self.items_now()), [1])

    def test_it_ranks_after_every_other_kind_of_work_and_needs_no_pr_slot(self):
        self.waiting()
        other = self.add("Discovered gap")
        ranked = self.run_grw("rank", "--no-probe")[1]["ranked"]
        self.assertEqual([r["id"] for r in ranked], [other, self.items_now()[1]["id"]])
        self.assertEqual((ranked[-1]["category"], ranked[-1]["action"]), ("acceptance-tests", "test-acceptance"))
        self.run_grw("done", other, "--evidence", "e", "--oracle", "none")
        got = self.run_grw("next", "--claim", "--no-probe")[1]
        self.assertEqual(got["next"]["read"].split("#")[1], "test-acceptance")
        self.assertEqual(self.items_now()[1]["state"], "running")

    def test_a_pass_adds_the_tested_label_and_comments_but_never_closes(self):
        self.waiting()
        code, out = self.run_grw("issue-tested", "1", "--evidence", "played the steps; 12/12 tests")
        self.assertEqual((code, out["outcome"]), (0, "passed"))
        self.assertEqual(self.fake.edits()[-1][-2:], ("--add-label", "tested live"))
        self.assertIn("**Tested.**", self.fake.stdin[self.fake.calls.index(self.fake.comments_posted()[-1])])
        self.assertFalse([c for c in self.fake.calls if c[:2] == ("issue", "close")])
        self.assertEqual(self.items_now()[1]["state"], "done")
        self.waiting("tested live")
        self.assertEqual([i["state"] for i in self.items_now().values()], ["done"])

    def test_the_profile_names_its_own_tested_label(self):
        self.set_acceptance(enabled=True, test={"how": HOW, "label": "tested in editor"})
        self.waiting()
        self.run_grw("issue-tested", "1", "--evidence", "played the steps")
        self.assertEqual(self.fake.edits()[-1][-2:], ("--add-label", "tested in editor"))

    def test_a_failure_comments_what_failed_adds_no_label_and_waits_for_a_person(self):
        self.waiting()
        out = self.run_grw("issue-tested", "1", "--failed", "the map does not open", "--evidence", "step 2")[1]
        self.assertEqual(out["outcome"], "failed")
        self.assertEqual(self.fake.edits(), [])
        self.assertEqual(self.items_now()[1]["state"], "waiting-on-human")
        self.assertEqual(self.waiting()["acceptance_tests"]["new"], [])

    def test_a_failure_takes_the_acceptance_label_off_when_the_profile_says_so(self):
        self.set_acceptance(enabled=True, test={"how": HOW, "on_failure": "remove-label"})
        self.waiting()
        out = self.run_grw("issue-tested", "1", "--failed", "the map does not open", "--evidence", "step 2")[1]
        self.assertEqual(out["outcome"], "failed")
        self.assertEqual(self.fake.edits()[-1][-2:], ("--remove-label", "ready for acceptance"))
        self.assertIn("took off the `ready for acceptance` label", self.fake.stdin[self.fake.calls.index(self.fake.comments_posted()[-1])])
        self.assertFalse([c for c in self.fake.calls if c[:2] == ("issue", "close")])
        self.assertEqual(self.items_now()[1]["state"], "dropped")

    def test_blocked_posts_nothing_and_comes_back_after_retry_hours(self):
        self.set_acceptance(enabled=True, test={"how": HOW, "retry_hours": 0})
        self.waiting()
        out = self.run_grw("issue-tested", "1", "--blocked", "the test machine does not answer")[1]
        self.assertEqual(out["outcome"], "blocked")
        self.assertEqual((self.fake.edits(), self.fake.comments_posted()), ([], []))
        self.assertEqual(self.items_now()[1]["state"], "waiting-on-machine")
        self.assertEqual(len(self.waiting()["acceptance_tests"]["retry"]), 1)
        self.assertEqual(self.items_now()[1]["state"], "ready")

    def test_taking_the_acceptance_label_off_drops_the_test(self):
        self.waiting()
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.assertEqual(len(self.run_grw("issue-sync")[1]["acceptance_tests"]["dropped"]), 1)
        self.assertEqual(self.items_now()[1]["state"], "dropped")

    def test_a_pass_is_refused_once_the_issue_no_longer_waits(self):
        self.waiting()
        self.fake.issues = [issue(1, "Crash", ("bug",))]
        self.assertEqual(self.run_grw("issue-tested", "1", "--evidence", "e")[0], 2)
        self.assertEqual(self.fake.edits(), [])

    def test_the_claim_key_is_the_issue_test_not_the_issue(self):
        import grw_remote
        self.assertEqual(grw_remote.key_for({"id": "g1", "title": "t", "accept_test_of": 7}), "accept-7")


if __name__ == "__main__":
    unittest.main()
