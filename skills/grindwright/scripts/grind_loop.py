#!/usr/bin/env python3
# harvestwright: ishandutta2007-awesome-agent-orchestration-platforms https://github.com/ishandutta2007/Awesome-Agent-Orchestration-Platforms tier - 2026-12-22 (wind-down before a hard stop, idea from the design notes of its fractal entry https://github.com/plasma-ai/fractal, Apache-2.0, written fresh)
"""Bounded outer driver: run fresh agent sessions on a continue prompt until the ledger says stop.

Each pass starts a new session, so nothing depends on one session's memory. It stops at the first of:
--max-sessions, --max-hours, the ledger allowing a stop, two sessions in a row that changed nothing,
or a failure it cannot wait out. A run that looks like a usage limit sleeps and tries again.
A session cannot see its own time limit, and the one still running at --session-minutes or --max-hours is killed. So each
session's prompt ends with that time and an earlier one to land by (--wind-down MINUTES sets the gap, 0 leaves the line out).

It installs nothing and schedules nothing. Default is a dry run; --go runs. How long it may run is the
owner's call, so both bounds are required. After --: the agent command (default claude -p). Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

GRW = Path(__file__).with_name("grw.py")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grind_report  # noqa: E402
LIMIT = re.compile(r"usage limit|rate limit|limit reached|hit your limit|overloaded|\b429\b", re.I)
CUT = re.compile(r"^Background tasks still running.*", re.M)
DEFAULT_COMMAND = ["claude", "-p", "--permission-mode", "auto", "--output-format", "json"]


def said_error(stdout):
    """The JSON result says is_error. `claude -p` has been reported to exit 0 that way on a rate limit."""
    try:
        result = json.loads(stdout or "")
    except ValueError:
        return False
    if isinstance(result, list):
        result = next((r for r in reversed(result) if isinstance(r, dict) and "is_error" in r), None)
    return isinstance(result, dict) and result.get("is_error") is True


def background_cut(stderr):
    """`claude -p` drops subagents and workflows at its idle cap, says so on stderr and still exits 0 (headless docs)."""
    found = CUT.search(stderr or "")
    return found.group(0).strip()[:300] if found else None


MODE_ENV = "GRINDWRIGHT_NO_NEW_WORK"  # one-shot "no new work" for this run; grw.py reads it
PROGRESS = ("done", "asked", "detached", "resolved", "redo", "drafted")


def records(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return [r for r in rows if isinstance(r, dict)]


def fingerprint(state, sid=None):
    """What counts as progress. Bookkeeping does not: opening, closing, discovering, or a checkpoint on idle work."""
    digest = hashlib.sha1()
    for item in records(Path(state) / "ledger.jsonl"):
        if sid and item.get("session") != sid:
            continue  # another member's progress is not this member's
        running = item.get("state") == "running"
        working = len(item.get("checkpoints", [])) if running else 0
        shown = "ready" if running else item.get("state")  # a claim or release alone is not progress
        digest.update(repr((item.get("id"), shown,bool(item.get("answered")), working)).encode())
    for event in records(Path(state) / "events.jsonl"):
        if event.get("type") in PROGRESS and (not sid or event.get("session") == sid):
            digest.update(repr((event.get("type"), event.get("id"), event.get("ts"))).encode())
    return digest.hexdigest()


def run_env(args):
    """The sessions' and checks' environment: --no-new-work adds the one-shot flag without touching the project's mode.json."""
    env = dict(os.environ)
    if getattr(args, "no_new_work", False):
        env[MODE_ENV] = "1"
    return env


def finishing(args, sessions, seconds):
    """--finish-at F: once F of --max-sessions or of --max-hours is spent, the run stops exploring and only finishes."""
    share = getattr(args, "finish_at", None)
    if not share:
        return False
    return sessions >= share * args.max_sessions or seconds >= share * args.max_hours * 3600


def quiet_stop(check):
    """New work is off and nothing owner-driven is left: a clean stop of its own, never drained, never no-progress."""
    return bool(check.get("may_stop") and check.get("stopped") == "no-new-work")


def verdict(state, sid=None, env=None):
    done = subprocess.run([sys.executable, str(GRW), "--state", str(state), *(["--session", sid] if sid else []), "session", "check"],
                          capture_output=True, text=True, encoding="utf-8", env=env)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"may_stop": True, "why": ["grw.py failed: " + (done.stderr or done.stdout)[:200]]}


def answer_wait(state):
    """Minutes a session may spend in grw.py wait-answers before it stops on human decisions alone. They come on top of
    --session-minutes, so a session waiting within its allowance is not killed as hung; --max-hours still bounds it."""
    try:
        profile = json.loads((Path(state) / "profile.json").read_text(encoding="utf-8"))
        return min(1440.0, max(0.0, float(profile.get("answer_wait_minutes", 120))))  # at most 24 hours
    except (OSError, ValueError, TypeError, AttributeError):
        return 120.0


def resolve(command):
    """Windows installs claude as a .cmd wrapper, which CreateProcess cannot find by its bare name."""
    found = shutil.which(command[0])
    return [found, *command[1:]] if found else None


def kill_tree(process):
    """Killing only a wrapper leaves the real agent running and holding the pipes."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGKILL)


def session(command, cwd, timeout, env=None):
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                               cwd=cwd, start_new_session=sys.platform != "win32", env=env)
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        process.communicate()
        raise
    return subprocess.CompletedProcess(command, process.returncode, out, err)


def plugins_loaded(stdout, need):
    """A headless session that silently lost the plugin must not be trusted."""
    if not need:
        return True
    return need in stdout


def note(args, text):
    if args.log:
        with open(args.log, "a", encoding="utf-8") as log:
            print(f"=== {text}", file=log)


def run(args, sleep=time.sleep, clock=time.monotonic):
    """A crew member gives back what it held however it stops, so its areas do not stay locked for the lease.
    Its stop reason goes to its own log at once: the crew prints results only when every member has ended."""
    result = {"ok": False, "stopped": "crashed"}
    args.passes = []
    started = grind_report.stamp()
    try:
        result = drive(args, sleep, clock)
        return result
    finally:
        result["passes"] = args.passes
        if getattr(args, "finish_from", None):
            result["finish_from"] = args.finish_from
        if args.go:
            note(args, "stopped: " + json.dumps({k: v for k, v in result.items() if k != "passes"}, ensure_ascii=False))
            if not getattr(args, "no_report", False):
                result["report"] = report(args, result, started)
        if args.session_id and args.go:
            subprocess.run([sys.executable, str(GRW), "--state", str(args.state), "--session", args.session_id, "session", "release", "--reason", "driver stopped"], capture_output=True)


def report(args, result, started):
    """A loop run on its own writes logs/run-ID.json and shows the run report; a crew member leaves that to the crew."""
    profile = grind_report.read_json(Path(args.state) / "profile.json", {}) or {}
    member = args.session_id or "solo"
    run = {"id": "run-" + started.replace(":", "").replace("T", "-")[:15], "project": profile.get("project"),
           "prompt": str(Path(args.prompt).resolve()), "started": started, "ended": grind_report.stamp(),
           "members": [{"member": member, "cwd": str(Path(args.cwd or ".").resolve()),
                        "result": {k: v for k, v in result.items() if k != "passes"}, "passes": args.passes}]}
    path = Path(args.state) / "logs" / f"{run['id']}.json"
    grind_report.write_run(path, run)
    return grind_report.finish(args.state, path)


def record(args, started, seconds, outcome, stdout):
    entry = {"n": len(args.passes) + 1, "started": started, "ended": grind_report.stamp(), "seconds": round(seconds), "outcome": outcome}
    entry.update({k: v for k, v in grind_report.usage_of(stdout).items() if v is not None})
    args.passes.append(entry)


def drive(args, sleep, clock):
    wanted = args.command or DEFAULT_COMMAND
    command = resolve(wanted)
    if not command:
        return {"ok": False, "stopped": "command-not-found", "command": wanted[0], "sessions": 0}
    env = run_env(args)
    prompt = f"Execute {Path(args.prompt).resolve().as_posix()}"  # the session runs in --cwd, so a relative path would miss
    if not args.go:
        return {"ok": True, "dry_run": True, "would_run": command + [prompt], "max_sessions": args.max_sessions,
                "max_hours": args.max_hours, "no_new_work": bool(getattr(args, "no_new_work", False)), "now": verdict(args.state, args.session_id, env)}
    began_run = clock()
    deadline = began_run + args.max_hours * 3600
    sessions, idle, waits, missing = 0, 0, 0, 0
    while True:
        if finishing(args, sessions, clock() - began_run) and env.get(MODE_ENV) != "1":
            env[MODE_ENV] = "1"  # the spend marker: from here this run only finishes what owners raised
            args.finish_from = sessions + 1
            note(args, f"finish phase from pass {sessions + 1}: {args.finish_at:.0%} of the budget spent; new work is off for this run")
        check = verdict(args.state, args.session_id, env)
        if quiet_stop(check):
            return {"ok": True, "stopped": "no-new-work", "why": check.get("why"), "waiting_on": check.get("waiting_on", []), "sessions": sessions}
        if check.get("may_stop") and not (args.discover_first and sessions == 0):
            return {"ok": True, "stopped": "ledger", "why": check.get("why"), "waiting_on": check.get("waiting_on", []), "sessions": sessions}
        if sessions >= args.max_sessions:
            return {"ok": True, "stopped": "max-sessions", "sessions": sessions}
        if clock() >= deadline:
            return {"ok": True, "stopped": "max-hours", "sessions": sessions}
        before = fingerprint(args.state, args.session_id)
        allowed = deadline - clock()
        if args.session_minutes:
            allowed = min(allowed, (args.session_minutes + answer_wait(args.state)) * 60)
        began, began_at = clock(), grind_report.stamp()
        try:
            done = session(command + [prompt + time_limit(allowed, getattr(args, "wind_down", None), time.time())], args.cwd, allowed, env)
        except subprocess.TimeoutExpired:
            record(args, began_at, clock() - began, "failed", "")
            return {"ok": False, "stopped": "session-timeout", "seconds": round(allowed), "sessions": sessions}
        output = (done.stdout or "") + (done.stderr or "")
        if args.log:
            with open(args.log, "a", encoding="utf-8") as log:
                print(f"=== pass {sessions + 1}, exit {done.returncode}", output, sep=chr(10), file=log)
        if (done.returncode != 0 or said_error(done.stdout)) and LIMIT.search(output):
            waits += 1
            if waits > args.max_waits or clock() + args.limit_wait >= deadline:
                return {"ok": False, "stopped": "usage-limit", "sessions": sessions}
            sleep(args.limit_wait)
            continue
        if done.returncode != 0:
            record(args, began_at, clock() - began, "failed", done.stdout)
            return {"ok": False, "stopped": "session-failed", "code": done.returncode, "tail": output[-500:], "sessions": sessions}
        sessions += 1
        if not plugins_loaded(output, args.require_text):
            missing += 1  # one miss is often a session that ended its turn mid-wait; two in a row is a lost plugin
            if missing >= 2:
                return {"ok": False, "stopped": "plugin-missing", "sessions": sessions}
            note(args, f"marker {args.require_text!r} missing from pass {sessions}; one more miss stops this member")
        else:
            missing = 0
        same = fingerprint(args.state, args.session_id) == before
        record(args, began_at, clock() - began, "idle" if same else "worked", done.stdout)
        cut = background_cut(done.stderr)
        if cut:
            args.passes[-1]["cut"] = cut
            note(args, f"pass {sessions} lost background work at claude's idle cap: {cut}. Raise CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS, "
                       "or have a session wait for its subagents before it ends its turn")
        idle = idle + 1 if same else 0
        if idle >= 2:
            if quiet_stop(verdict(args.state, args.session_id, env)):
                continue  # the top of the loop stops it as no-new-work
            return {"ok": False, "stopped": "no-progress", "sessions": sessions}


def wind_down_seconds(allowed, minutes=None):
    """How long before the kill a session should start landing its work: a tenth of its time, 2 to 15 minutes, or as asked.

    Never more than half the session, so a short one still works before it lands.
    """
    gap = minutes * 60 if minutes is not None else min(max(allowed / 10, 120), 900)
    return min(gap, allowed / 2)


def time_limit(allowed, minutes, now):
    """The text that tells a session when it is killed and when to land its work, or "" with --wind-down 0.

    One line on purpose: cmd.exe cuts an argument at its first newline when the agent is a .cmd or .bat wrapper.
    The times carry their UTC offset, or the hour after the clocks go back would read as the hour before.
    """
    gap = wind_down_seconds(allowed, minutes)
    if gap <= 0:
        return ""

    def at(seconds):
        return datetime.fromtimestamp(seconds).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")

    return (f" TIME LIMIT: the driver kills this session at {at(now + allowed)} local time, in the middle of a step "
            f"if need be. It is {at(now)} now. Work as usual until {at(now + allowed - gap)}: ending earlier because of this limit "
            "wastes the session. Read the clock along with commands you run anyway, not in a step of its own. From that time on "
            "start nothing new: record in the ledger and HANDOFF.md where the item stands and the next step, commit that and your work as the "
            "prompt and the project's rules allow (`git status` shows whether this is a repository), and end. Start no command "
            "that could still be running at the kill. The prompt's own stop points still hold.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("prompt", help="the continue prompt file")
    parser.add_argument("--state", default="ai-docs/grind")
    parser.add_argument("--cwd", default=None)
    parser.add_argument("--max-sessions", type=int, required=True)
    parser.add_argument("--max-hours", type=float, required=True)
    parser.add_argument("--session-minutes", type=float, help="longest one session may run, plus the profile's answer_wait_minutes (default 120; at most 1440, 24 hours); --max-hours always applies")
    parser.add_argument("--wind-down", type=float, metavar="MINUTES", help="tell each session to start landing its work this long before it is killed (default a tenth of its time, 2 to 15 minutes, never over half of it); 0 tells it nothing")
    parser.add_argument("--limit-wait", type=int, default=1800, help="seconds to sleep on a usage limit")
    parser.add_argument("--max-waits", type=int, default=4)
    parser.add_argument("--require-text", help="text the session output must contain; use the continue prompt's file name (every session prints the start command), not the plugin name, which replies often omit")
    parser.add_argument("--log", help="append each session's output to this file")
    parser.add_argument("--session-id", help="this member's name when several sessions share the state")
    parser.add_argument("--discover-first", action="store_true",
                        help="run session 1 even when the ledger has nothing selectable, after a person widened the rules")
    parser.add_argument("--no-new-work", action="store_true",
                        help="this run only answers what owners raised (reviews, answers, green lights); the project's stored mode is untouched")
    parser.add_argument("--finish-at", type=float, metavar="F",
                        help="spend marker, 0 < F < 1: once F of --max-sessions or --max-hours is spent, the rest of the run is --no-new-work")
    parser.add_argument("--no-report", action="store_true", help="do not build or show the run report (a crew builds its own)")
    parser.add_argument("--go", action="store_true", help="really run; without it, print what would run")
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if "--" in argv:
        split = argv.index("--")
        argv, command = argv[:split], argv[split + 1:]
    args = parser.parse_args(argv)
    args.command = command
    if args.finish_at is not None and not 0 < args.finish_at < 1:
        parser.error("--finish-at takes a share between 0 and 1, such as 0.8")
    if args.wind_down is not None and not 0 <= args.wind_down < float("inf"):  # also refuses nan
        parser.error("--wind-down takes minutes, 0 or more")
    result = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
