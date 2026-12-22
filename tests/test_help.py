"""Every command of every script says in --help what it does."""
import ast
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "grindwright" / "scripts"


def without_help(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n.args[0].value for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_parser"
            and n.args and isinstance(n.args[0], ast.Constant) and not any(k.arg == "help" for k in n.keywords)]


class EveryCommandExplainsItself(unittest.TestCase):
    def test_help(self):
        self.assertEqual({p.name: w for p in SCRIPTS.glob("*.py") if (w := without_help(p))}, {})


if __name__ == "__main__":
    unittest.main()
