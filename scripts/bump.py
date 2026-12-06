"""The plugin's version, set in one step everywhere it lives, from change files.

    python scripts/bump.py                  check: the copies agree, every file in changes/ is well formed, and nothing
                                            was written under "## Unreleased" in CHANGELOG.md (exit 1 if not)
    python scripts/bump.py --release        fold changes/*.md into CHANGELOG.md under the next version and set it
                                            everywhere (the version workflow runs this on every push to main); prints
                                            version=X.Y.Z, or nothing when changes/ is empty
    python scripts/bump.py --notes X.Y.Z    print that version's CHANGELOG section, for the GitHub release
    python scripts/bump.py X.Y.Z            set a version by hand: every copy and a CHANGELOG heading

A pull request never edits the version or the top of CHANGELOG.md. It adds one file, changes/<branch>.md: the first
line is "bump: patch", "bump: minor" or "bump: major", then a blank line, then its CHANGELOG entry, one or more
"- " bullets. Each pull request writes its own file, so two of them never edit the same lines. The largest bump
waiting decides the next version. Idea and shape from askwright's scripts/bump.py.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVELS = ("patch", "minor", "major")
BUMP_RE = re.compile(r"bump: (major|minor|patch)\n\n(- .+)", re.S)
# Every copy of the version: path relative to the root, and the pattern whose group 2 is the version.
COPIES = (
    (".claude-plugin/plugin.json", re.compile(r'("version":\s*")([^"]+)(")')),
    ("plugin.json", re.compile(r'("version":\s*")([^"]+)(")')),
    ("skills/grindwright/scripts/grw.py", re.compile(r'^(VERSION = ")([^"]+)(")', re.M)),
    ("skills/grindwright/SKILL.md", re.compile(r'^(  version: ")([^"]+)(")', re.M)),
)
UNRELEASED = "## Unreleased\n"


def read(path):
    """Text with \\n line ends, and whether the file used \\r\\n (a Windows working tree), so a write keeps them."""
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def versions(root=ROOT):
    return {name: pattern.search(read(root / name)[0]).group(2) for name, pattern in COPIES}


def fragments(root=ROOT):
    """[(path, level, entry)] for every change file, and the problems with malformed ones."""
    found, problems = [], []
    changes = root / "changes"
    for path in sorted(changes.glob("*.md")) if changes.is_dir() else []:
        if path.name.lower() == "readme.md":
            continue
        m = BUMP_RE.fullmatch(read(path)[0].strip() + "\n")
        if not m:
            problems.append(f"changes/{path.name}: first line must be 'bump: patch|minor|major', then a blank line, "
                            "then the CHANGELOG entry as '- ' bullets")
            continue
        found.append((path, m.group(1), m.group(2).rstrip("\n")))
    return found, problems


def unreleased_text(log):
    """What sits between "## Unreleased" and the next heading: empty unless someone wrote there by hand."""
    start = log.find(UNRELEASED)
    if start < 0:
        return None
    rest = log[start + len(UNRELEASED):]
    nxt = re.search(r"^## ", rest, re.M)
    return (rest[:nxt.start()] if nxt else rest).strip()


def next_version(version, level):
    major, minor, patch = (int(n) for n in version.split("."))
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def set_version(new, entries=(), root=ROOT, today=None):
    """Write the version to every copy, open its CHANGELOG heading, and put the entries under it."""
    for name, pattern in COPIES:
        text, crlf = read(root / name)
        write(root / name, pattern.sub(lambda m: m.group(1) + new + m.group(3), text, count=1), crlf)
    path = root / "CHANGELOG.md"
    log, crlf = read(path)
    if re.search(rf"^## {re.escape(new)}\b", log, re.M):
        return
    start = log.index(UNRELEASED)
    rest = log[start + len(UNRELEASED):]
    nxt = re.search(r"^## ", rest, re.M)
    tail = rest[nxt.start():] if nxt else ""
    written = (rest[:nxt.start()] if nxt else rest).strip()  # anything written there by hand goes in too
    items = ([written] if written else []) + list(entries)
    section = f"## {new} ({today or dt.date.today().isoformat()})\n\n" + ("\n".join(items) + "\n\n" if items else "")
    write(path, log[:start] + UNRELEASED + "\n" + section + tail, crlf)


def notes(version, root=ROOT):
    log = read(root / "CHANGELOG.md")[0]
    m = re.search(rf"^## {re.escape(version)}\b.*?\n(.*?)(?=^## |\Z)", log, re.M | re.S)
    return m.group(1).strip() if m else ""


def check(root=ROOT):
    problems = []
    seen = versions(root)
    if len(set(seen.values())) != 1:
        problems.append("version copies disagree: " + ", ".join(f"{k} {v}" for k, v in seen.items()))
    problems += fragments(root)[1]
    written = unreleased_text(read(root / "CHANGELOG.md")[0])
    if written is None:
        problems.append('CHANGELOG.md has no "## Unreleased" heading')
    elif written:
        problems.append('CHANGELOG.md has text under "## Unreleased": move it to changes/<branch>.md '
                        "(bump line, blank line, the entry), see changes/README.md")
    return problems, next(iter(seen.values()))


def release(root=ROOT, today=None):
    """Fold every change file into the next version. Returns the version, or None when there is nothing to release."""
    found, problems = fragments(root)
    if problems:
        raise SystemExit("\n".join(problems))
    if not found:
        return None
    level = max((lv for _, lv, _ in found), key=LEVELS.index)
    new = next_version(versions(root)[COPIES[0][0]], level)
    set_version(new, [e for _, _, e in found], root, today)
    for path, _, _ in found:
        path.unlink()
    print(f"released {new} ({level}) from {len(found)} change file(s)", file=sys.stderr)
    return new


def main(argv):
    if not argv:
        problems, version = check()
        for p in problems:
            print(p)
        if problems:
            return 1
        waiting = len(fragments()[0])
        print(f"versions agree: {version}; {waiting} change file(s) waiting")
        return 0
    if argv == ["--release"]:
        new = release()
        if new:
            print(f"version={new}")
        return 0
    if len(argv) == 2 and argv[0] == "--notes":
        print(notes(argv[1]))
        return 0
    if len(argv) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+", argv[0]):
        print("usage: bump.py [--release | --notes X.Y.Z | X.Y.Z]")
        return 2
    set_version(argv[0])
    print(f"set {argv[0]}: " + ", ".join(name for name, _ in COPIES) + ", CHANGELOG.md heading")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
