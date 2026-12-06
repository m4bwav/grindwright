import pathlib
import re
import unittest

SKILL = pathlib.Path(__file__).resolve().parents[1] / "skills" / "grindwright"


class ReferenceLinks(unittest.TestCase):
    def test_every_skill_link_resolves(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for target in re.findall(r"\]\((references/[^)#]+)", text):
            self.assertTrue((SKILL / target).is_file(), target)

    def test_game_systems_reference(self):
        text = (SKILL / "references" / "game-systems.md").read_text(encoding="utf-8")
        self.assertIn("references/game-systems.md", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        for needle in (".bad", "host", "version", "end_turn", "Cap model calls"):
            self.assertIn(needle, text)
        self.assertNotIn("\u2014", text)

    def test_level_validation_in_testing_lane(self):
        text = (SKILL / "references" / "loop.md").read_text(encoding="utf-8")
        for needle in ("validate every level at load", "solution steps", "replays them", "test gap"):
            self.assertIn(needle, text)


class ActionsDoc(unittest.TestCase):
    """next points every action but work at its section of actions.md, so SKILL.md need not carry them."""

    def test_every_action_the_selector_names_has_a_section(self):
        import sys
        sys.path.insert(0, str(SKILL / "scripts"))
        import grw
        headings = set(re.findall(r"^## (\S+)$", (SKILL / "references" / "actions.md").read_text(encoding="utf-8"), re.M))
        for action, section in grw.ACTION_SECTIONS.items():
            self.assertIn(section, headings, action)
        source = "".join((SKILL / "scripts" / name).read_text(encoding="utf-8") for name in ("grw.py", "grw_handoff.py"))
        emitted = set(re.findall(r'"action"\]? ?[:=] ?"([a-z-]+)"', source)) | set(re.findall(r'\["action"\] = "([a-z-]+)"', source))
        self.assertGreater(len(emitted), 8)
        self.assertEqual(emitted - set(grw.ACTION_SECTIONS) - {"work"}, set())

    def test_next_carries_read_except_for_work(self):
        import sys
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from test_crew import Base

        class Run(Base):
            def runTest(self):
                pass
        case = Run()
        case.setUp()
        try:
            _, empty = case.run_grw("next", "--no-probe")
            self.assertEqual(empty["next"]["read"], "references/actions.md#" + empty["next"]["action"])
            case.add("shop screen")
            _, work = case.run_grw("next", "--no-probe")
            self.assertEqual(work["next"]["action"], "work")
            self.assertNotIn("read", work["next"])
        finally:
            case.doCleanups()


if __name__ == "__main__":
    unittest.main()
