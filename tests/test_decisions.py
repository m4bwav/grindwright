"""Tests for grind_decisions.py: verbatim words, generated DECISIONS.md, hand-edit check."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"))
import grind_decisions as gd  # noqa: E402


class DecisionsTest(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp()
        self.md = Path(self.state) / "DECISIONS.md"

    def test_words_kept_verbatim_and_ids_count_up(self):
        said = 'Make it "juicier" | bolder\nnot grey-green.'
        first = gd.add(self.state, "palette saturation up", words=said, when="2026-11-28 10:00")
        second = gd.add(self.state, "page file raised", when="2026-11-28 11:00")
        self.assertEqual((first["id"], second["id"]), ("D001", "D002"))
        log = [json.loads(x) for x in (Path(self.state) / "decisions.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(log[0]["words"], said)
        text = self.md.read_text(encoding="utf-8")
        self.assertIn('| D001 | 2026-11-28 10:00 | "Make it "juicier" \\| bolder<br>not grey-green." |', text)
        self.assertIn("| D002 | 2026-11-28 11:00 | *recorded* |", text)
        self.assertLess(text.index("D002"), text.index("D001"))
        self.assertEqual(gd.check(self.state), [])

    def test_hand_edit_and_stale_are_caught(self):
        gd.add(self.state, "ship build 3", words="Ship it.")
        self.md.write_text(self.md.read_text(encoding="utf-8").replace("Ship it.", "Ship it soon."), encoding="utf-8")
        self.assertIn("edited by hand", gd.check(self.state)[0])
        gd.build(self.state)
        with (Path(self.state) / "decisions.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": "D002", "when": "x", "changed": "y"}) + "\n")
        self.assertIn("out of date", gd.check(self.state)[0])


if __name__ == "__main__":
    unittest.main()
