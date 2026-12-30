#!/usr/bin/env python3
# harvestwright: gh-claude-task-master https://github.com/eyaltoledano/claude-task-master tier - 2026-11-28 (dependency_problems: idea only, written fresh)
"""grindwright: the work ledger and selector for grinding on an indie game or a long creative project (film, video, story).

State lives in one folder (default ai-docs/grind in the current directory, or --state):
  profile.json  lanes, people, hosts, guards for this project
  road.json     the road to finished
  ledger.jsonl  one work item per line, sorted by id, so git merges stay small
  events.jsonl  append-only history; metrics read it
  rules.jsonl   answers turned into rules
  session.json  the running session's budget and pause state (sessions/<name>.json when named)
  BOARD.md, WAITING.md  generated for people: who works where, which decisions are waited on
  pr_watch.json, slots.json  what the last sync read of each open PR, and the open PR count; safe to delete

Every command prints one JSON object on one line (--pretty, or "pretty": true in the profile, indents it), except plan, which prints markdown. Exit 0 ok, 1 usage or
state error, 2 a gate refused (the JSON says why). Standard library only, Python 3.9 or newer.
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import grw_handoff
import grw_remote
import grw_work
import grw_status
import grw_product
from grw_work import Refused
from run_limited import run_limited

VERSION = "0.33.0"
FORMAT = 1
STATES = ("ready", "running", "waiting-on-human", "waiting-on-machine", "done", "dropped")
COST_UNITS = {"S": 1, "M": 3, "L": 8}
HIGH_VALUE = 3
HIGH_HUMAN_MIN = 30
LEASE_HOURS = 6
SOLO = "solo"
DISCOVER_HOURS = 4
HANDLING_HOURS = 2
ANSWER_QUIET_MINUTES = 15
ANSWER_WAIT_MINUTES = 120  # profile answer_wait_minutes; 0 turns the wait off (owner: 2 hours)
ANSWER_WAIT_MAX = 1440  # owner's ruling 2026-12-06: wait up to 24 hours, never longer
ANSWER_CALL_SECONDS = 540  # one wait-answers call stays under the 10-minute cap on a foreground tool call
METER_SECONDS = 10  # for the command the profile names as its token meter
OUTWARD = ("post", "publish", "deploy", "store-page", "outreach", "install-hooks")
PLACEHOLDER_GUESS = re.compile(r"no guess|placeholder|\btbd\b|\btodo\b|not sure|unknown|n/a", re.I)
DEFAULT_PROFILE = {
    "format": FORMAT,
    "project": "",
    "repo": ".",
    "min_value": 2,
    "escalate_after": 2,
    "people": {},
    "lanes": {},
    "hosts": {},
    "guards": {"merge": "deny: no merge right set in the profile", "touch_main": "deny: use a branch", "stack_on_pending": "deny"},
    "read_only_paths": [],
    "text_bans": [],
    "discover": ["test", "missing tests", "balance", "gaps", "marketing"],
}
# Lane kinds: which plugins close a lane when missing, and the maintenance share cap.
LANE_DEFAULTS = {
    "art": ["comfyui-gen"],
    "animation": ["pixelwright"],
    "sound": [("sfxwright", "musicwright")],  # a tuple or nested list: any one is enough
    "music": ["musicwright"],
    "video": [("cinewright", "comfyui-gen")],
    "juice": ["game-juice"],
    "balance": ["ludowright"],
    "marketing": ["marketwright"],
    "model": ["polywright"],
    "writing": [("everwrite", "editwright")],
    "voice": ["voicewright"],
    "edit": [("cinewright", "comfyui-gen")],
    "demo": [],  # dormant until the profile sets demo.enabled; see references/demo.md
}
MAX_SET_QUESTIONS = 12
MAINT_SHARE_CAP = 0.2
META_SHARE_CAP = 0.1
# Oracle ladder, weakest first. Only "human" proves a game is good; the rest prove it is not broken.
ORACLES = ("none", "compile", "tests", "boot", "scripted-play", "snapshot", "human")
ASSET_KINDS = ("art", "animation", "sound", "music", "video", "model", "voice")
# Lanes whose changes a reviewer sees: their PRs, issues and PR comments carry screenshots. A lane may set "visible".
VISIBLE_KINDS = grw_work.VISIBLE_KINDS
CONFIDENCE = {"low": 0.7, "medium": 0.85, "high": 1.0}
# Within one priority tier, plain work goes first: small and sure beats large and murky at equal value.
PLAINNESS = {"S": 1.15, "M": 1.0, "L": 0.85}
SHARE_WINDOW = 10
QUIET_STOP = ("new work is off and nothing owner-driven is left: idle is the right outcome here, not a drained ledger; "
              "do not discover, survey or propose. Stop, and say plainly that new work is off (grw.py new-work on restarts it)")


def now():
    fixed = os.environ.get("GRINDWRIGHT_NOW")
    if fixed:
        return dt.datetime.fromisoformat(fixed)
    return dt.datetime.now().astimezone().replace(microsecond=0).replace(tzinfo=None)


def stamp():
    return now().isoformat(timespec="seconds")


def parse_time(text):
    return dt.datetime.fromisoformat(text).replace(tzinfo=None)


# ---------------------------------------------------------------- storage

class Store:
    def __init__(self, root, sid=SOLO):
        self.root = Path(root)
        self.sid = sid or SOLO
        self.profile_path = self.root / "profile.json"
        self.road_path = self.root / "road.json"
        self.ledger_path = self.root / "ledger.jsonl"
        self.events_path = self.root / "events.jsonl"
        self.rules_path = self.root / "rules.jsonl"
        self.session_path = self.root / "session.json" if self.sid == SOLO else self.root / "sessions" / f"{self.sid}.json"

    def require(self):
        if not self.profile_path.exists():
            raise SystemExit(f"no grindwright state at {self.root}: run grw.py init first")

    def profile(self):
        self.require()
        merged = dict(DEFAULT_PROFILE)
        merged.update(read_json(self.profile_path, {}))
        return merged

    def road(self):
        return read_json(self.road_path, {"finished_means": "", "milestones": [], "confirmed": False})

    def items(self):
        return read_jsonl(self.ledger_path)

    def save_items(self, items):
        lines = [json.dumps(i, ensure_ascii=False, sort_keys=True) for i in sorted(items, key=lambda x: x["id"])]
        write_atomic(self.ledger_path, "\n".join(lines) + ("\n" if lines else ""))

    def events(self):
        return read_jsonl(self.events_path)

    def token_mark(self):
        """The token meter's reading, read once per run from the profile's "meter" command (prints a number)."""
        if not hasattr(self, "_mark"):
            self._mark = None
            cmd = read_json(self.profile_path, {}).get("meter")
            if cmd:
                try:
                    out = run_limited(cmd, METER_SECONDS, shell=True, capture_output=True, text=True).stdout
                    found = re.search(r"\d[\d,_]*", out or "")
                    self._mark = int(re.sub(r"[,_]", "", found.group())) if found else None
                except (OSError, subprocess.SubprocessError, ValueError):
                    self._mark = None
        return self._mark

    def event(self, kind, **fields):
        row = {"ts": stamp(), "type": kind}
        if self.sid != SOLO:
            row["session"] = self.sid
        mark = self.token_mark()
        if mark is not None:
            row["mark"] = mark
        row.update(fields)
        with open(self.events_path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    def repo_path(self):
        return project_repo(self, self.profile().get("repo", "."))

    def session(self):
        return read_json(self.session_path, {})

    def save_session(self, session):
        write_atomic(self.session_path, json.dumps(session, indent=1, ensure_ascii=False) + "\n")


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def read_jsonl(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def write_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".grw-")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.replace(tmp, path)


def find_item(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item
    raise SystemExit(f"no item {item_id}")


def touch(item):
    item["updated"] = stamp()


@contextlib.contextmanager
def state_lock(root, wait=120, stale=300):
    """Concurrent sessions are normal: one writer at a time, and a dead writer's lock goes stale."""
    path = Path(root) / ".lock"
    deadline = time.time() + wait
    while True:
        try:
            os.close(os.open(str(path), os.O_CREAT | os.O_EXCL))
            break
        except PermissionError as exc:
            raise SystemExit(f"state folder is not writable: {exc}")
        except OSError as exc:
            if not isinstance(exc, FileExistsError):
                raise SystemExit(f"state folder is not writable: {exc}")
            try:
                if time.time() - path.stat().st_mtime > stale:
                    path.unlink()
                    continue
            except OSError:
                continue
            if time.time() > deadline:
                raise SystemExit(f"state is locked: {path}")
            time.sleep(0.1)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            path.unlink()


# ---------------------------------------------------------------- scoring

def item_class(item):
    high_value = item["value"] >= HIGH_VALUE
    high_human = item.get("human_min", 0) >= HIGH_HUMAN_MIN
    if high_value and not high_human:
        return "best"
    if high_value:
        return "worth-the-ask"
    if not high_human:
        return "filler"
    return "worst"


def base_value(item, road):
    """Value counts squared so that it dominates; a road milestone's weight scales it."""
    weight = 1.0
    for stone in road.get("milestones", []):
        if stone.get("id") == item.get("road"):
            weight = {1: 1.0, 2: 1.25, 3: 1.5}.get(stone.get("weight", 1), 1.0)
    return item["value"] ** 2 * weight * CONFIDENCE.get(item.get("confidence", "high"), 1.0)


def human_discount(item):
    return 1.0 / (1.0 + item.get("human_min", 0) / 30.0)


def live_dependents(item, items):
    return [o for o in items if item["id"] in o.get("blocked_by", []) and o["state"] not in ("done", "dropped")]


def best_dependent(item, items, road, seen=None):
    """The best score among everything waiting on this item, however indirectly: a helper ranks with its users."""
    seen = seen if seen is not None else {item["id"]}
    best = 0.0
    for other in live_dependents(item, items):
        if other["id"] not in seen:
            seen.add(other["id"])
            best = max(best, base_value(other, road) * human_discount(other), best_dependent(other, items, road, seen))
    return best


def score_item(item, items, road, idle_hosts=()):
    """Return (score, reasons). Value first; human minutes discount; the rest only nudge."""
    value = base_value(item, road)
    discount = human_discount(item)
    score = value * discount
    why = [f"value {item['value']} -> {value:g}", f"human {item.get('human_min', 0)} min x{discount:.2f}"]
    freed = live_dependents(item, items)
    if freed:
        bonus = min(value, sum(base_value(o, road) for o in freed) * 0.25)
        score += bonus
        why.append(f"unblocks {len(freed)} +{bonus:g}")
        inherited = best_dependent(item, items, road)
        if inherited > score:
            score = inherited
            why.append(f"needed by work worth {inherited:g}")
    age = (now() - parse_time(item.get("updated", stamp()))).days
    if age > 0:
        factor = 1 + min(0.3, 0.02 * age)
        score *= factor
        why.append(f"{age} d old x{factor:.2f}")
    plain = PLAINNESS.get(item.get("cost", "M"), 1.0)
    if plain != 1.0:
        score *= plain
        why.append(f"{'straightforward' if plain > 1 else 'large'} (cost {item.get('cost')}) x{plain:.2f}")
    if idle_hosts and item.get("host"):
        if any(item["host"] in tags for tags in idle_hosts):
            score *= 1.1
            why.append("idle machine x1.10")
    return round(score, 3), why


def unfinished_blockers(item, items):
    finished = {i["id"] for i in items if i["state"] in ("done", "dropped")}
    return [b for b in item.get("blocked_by", []) if b not in finished]


def release_blocked(items):
    """A claimed item that now waits on another item is not being worked on: back to ready, deferred by select."""
    released = []
    for item in items:
        if item["state"] == "running" and unfinished_blockers(item, items):
            item["state"] = "ready"
            item.pop("lease_until", None)
            touch(item)
            released.append(item["id"])
    return released


def lane_of(profile, item):
    return profile.get("lanes", {}).get(item.get("lane"), {})


def lane_share(events, lane):
    worked = [e.get("lane") for e in events if e.get("type") in ("claim",)][-SHARE_WINDOW:]
    if not worked:
        return 0.0
    return worked.count(lane) / len(worked)


def same_person(left, right):
    """People are matched without case: a ledger saying Alex and a profile saying alex are one person."""
    return str(left or "").lower() == str(right or "").lower()


def open_for_person(items, person):
    sets = {i.get("set") or i["id"] for i in items if i["state"] == "waiting-on-human" and same_person(i.get("person"), person)}
    return len(sets)


def canonical_person(profile, person):
    """The profile name for `person`, matching the name or any of its `aliases` (case ignored); None when unknown."""
    for name, entry in (profile.get("people") or {}).items():
        if same_person(name, person) or any(same_person(a, person) for a in (entry or {}).get("aliases", [])):
            return name
    return None


def check_person(profile, person):
    """Return the profile name for `person`. A name the people list does not know (as a name or an alias) is refused,
    never guessed: an unknown name would silently get the default review cap of 3 (2026-11-16: a GitHub login was
    passed where the profile said 'jenny'). Add logins and nicknames as `aliases` on the person."""
    people = profile.get("people") or {}
    if not person or not people:
        return person
    name = canonical_person(profile, person)
    if name is None:
        known = ", ".join(f"{k} (aliases: {', '.join(v.get('aliases', []))})" if (v or {}).get("aliases") else k for k, v in sorted(people.items()))
        raise Refused([f"unknown person '{person}': profile.json people are {known}. Use one of those, "
                       "or ask the owner and add it to profile.json (a new person, or an alias under people.<name>.aliases)"])
    return name


def review_cap(profile, person):
    name = canonical_person(profile, person)
    return (profile.get("people") or {}).get(name, {}).get("review_cap", 3) if name else 3


def machine_lanes(profile):
    """The profile's `machines` as {name: {key: [lanes]}}. One lane may stand there as plain text, and lanes given
    without a key are the ones the computer takes. What is neither is left out; doctor names it."""
    machines = profile.get("machines")
    if not isinstance(machines, dict):
        return {}
    out = {}
    for name, entry in machines.items():
        entry = entry if isinstance(entry, dict) else {"lanes": entry}
        out[name] = {key: [entry[key]] if isinstance(entry[key], str) else [str(lane) for lane in entry[key]]
                     for key in ("lanes", "skip_lanes") if isinstance(entry.get(key), (str, list))}
    return out


def other_machine(profile, item):
    """Why the item's lane is not this computer's, by `machines.<name>.lanes` or `skip_lanes` in the profile; None when it is.
    What the owner said or answered here stays here: no other computer's ledger knows it."""
    machines = machine_lanes(profile)
    if not machines or item.get("owner_note") or item.get("answered") or not item.get("lane"):
        return None
    me = grw_remote.machine((profile.get("work") or {}).get("remote"))
    mine = next((entry for name, entry in machines.items() if name.lower() == me.lower()), {})
    lane, only = item["lane"], mine.get("lanes")
    if lane in mine.get("skip_lanes", ()) or (only is not None and lane not in only):
        return f"lane {lane} is another computer's: machines.{me} in profile.json"
    return None


def area_key(area):
    return re.sub(r"[/\\*]+$", "", str(area).replace("\\", "/")).lower()


def areas_overlap(left, right):
    left, right = area_key(left), area_key(right)
    return left == right or left.startswith(right + "/") or right.startswith(left + "/")


def item_areas(profile, item):
    """What an item works in: its own paths, plus its lane's. resource:editor style names work the same way."""
    return list(item.get("areas", [])) + list(lane_of(profile, item).get("areas", []))


def owner_of(item):
    return item.get("session", SOLO)


def fence(store, item):
    """Refuse a write from a session whose lease ran out and whose item another session now runs (a zombie)."""
    if item["state"] == "running" and owner_of(item) != store.sid:
        raise Refused([f"{item['id']} is running in {owner_of(item)}: your lease ran out and it was claimed again; "
                       "stop, and leave your branch for that session to read"])


def area_clashes(profile, item, items, sid):
    mine = item_areas(profile, item)
    return [f"{a} is held by {owner_of(o)} ({o['id']})" for o in items if o["state"] == "running" and owner_of(o) != sid and o["id"] != item["id"]
            for a in mine if any(areas_overlap(a, b) for b in item_areas(profile, o))]


def handled_elsewhere(item, sid):
    held = item.get("handling")
    return bool(held) and held.get("session") != sid and parse_time(held["until"]) > now()


ORDER = ("owner-note", "pr-conflicts", "pr-comments", "pr-pictures", "answers", "handoff", "tickets", "other", "acceptance-tests")
OPEN_PR_KEYS = ("conflict_of", "review_of", "shots_of", "images_of")  # work on a PR that is already open: it needs no new slot


def order_of(profile):
    """The profile's `order`, first wins; categories it leaves out keep their default place after the listed ones.
    The owner's own request always comes first: a profile cannot rank routine work above it."""
    listed = [c for c in profile.get("order") or () if c in ORDER and c != "owner-note"]
    rest = [c for c in ORDER if c not in listed and c != "owner-note"]
    return {c: i for i, c in enumerate(["owner-note"] + listed + rest)}


def category(entry, item):
    if entry["action"] == "act-on-owner-note":
        return "owner-note"
    if item.get("conflict_of"):
        return "pr-conflicts"
    if item.get("review_of"):
        return "pr-comments"
    if item.get("shots_of") or item.get("images_of"):
        return "pr-pictures"
    if item.get("accept_test_of"):
        return "acceptance-tests"
    named = {"act-on-answers": "answers", "continue-handoff": "handoff"}.get(entry["action"])
    return named or ("tickets" if item.get("issue") else "other")


def ticket_sources(profile):
    work = profile.get("work", {})
    lists = [work[k]["path"] for k in ("tasks", "todo") if isinstance(work.get(k), dict) and work[k].get("path")]
    return lists + list(work.get("plans") or ["unbuilt design-doc sections"]) + ["open issues"]


def select(profile, road, items, events, session, hosts_alive=None, hosts_idle=(), closed=None, sid=SOLO, quiet=False, gates=None,
           slots=None):
    """Rank everything. Returns dict with ranked, deferred, answers_first, redo. No side effects.
    quiet: new work is off, so only owner-driven items rank (references/new-work.md).
    gates: paused and handed-off items to defer or offer to continue (grw_handoff.gates)."""
    done_ids = {i["id"] for i in items if i["state"] in ("done", "dropped")}
    remaining = None
    if session.get("budget"):
        remaining = session["budget"] - session.get("used", 0)
    since = session.get("started", "")
    if sid != SOLO:  # one pass serves every member of the crew
        since = (now() - dt.timedelta(hours=DISCOVER_HOURS)).isoformat(timespec="seconds")
    discovered = any(e.get("type") == "discover" and e.get("ts", "") >= since for e in events)
    ranked, deferred, capped = [], [], []
    for item in items:
        if item.get("held_remote") and item["state"] == "ready" and item["held_remote"].get("until", "") > now().isoformat(timespec="seconds"):
            held = item["held_remote"]
            deferred.append({"id": item["id"], "title": item["title"], "why": [f"claimed on machine {held.get('machine')} ({held.get('session')}) until {held.get('until')}: another computer is on it"]})
            continue
        if item.get("held_pr") and item["state"] == "ready":
            deferred.append({"id": item["id"], "title": item["title"], "why": [f"PR #{item['held_pr']['pr']} already carries this issue: its work is in review"]})
            continue
        if handled_elsewhere(item, sid):
            deferred.append({"id": item["id"], "title": item["title"], "why": [f"being handled by {item['handling']['session']}"]})
            continue
        gate = (gates or {}).get(item["id"]) or {}
        if gate.get("defer"):
            deferred.append({"id": item["id"], "title": item["title"], "why": gate["defer"]})
            continue
        if gates is None and item.get("paused_by") and item["paused_by"] != sid and sid != SOLO:
            deferred.append({"id": item["id"], "title": item["title"], "why": [f"paused by {item['paused_by']}: its work is on that session's branch, so leave it to that session (claim --take-over moves it)"]})
            continue
        away = other_machine(profile, item) if item["state"] in ("ready", "drafted") else None
        if away:
            deferred.append({"id": item["id"], "title": item["title"], "why": [away]})
            continue
        if quiet and item["state"] in ("ready", "drafted") and not grw_work.owner_driven(item):
            deferred.append({"id": item["id"], "title": item["title"], "held": "new-work-off",
                             "why": ["new work is off: no owner raised this; it waits for grw.py new-work on"]})
            continue
        if item["state"] == "drafted":
            person = item.get("person")
            cap = review_cap(profile, person)
            if slots is not None and slots["free"] <= 0:
                deferred.append({"id": item["id"], "title": item["title"], "why": [f"drafted; {slot_text(slots)}"]})
            elif slots is None and open_for_person(items, person) >= cap:
                deferred.append({"id": item["id"], "title": item["title"], "why": [f"drafted; {person}'s review queue is at its cap of {cap}"]})
            else:
                score, why = score_item(item, items, road, hosts_idle)
                ranked.append({"id": item["id"], "title": item["title"], "lane": item.get("lane"), "score": score,
                               "class": item_class(item), "action": "ask-drafted", "category": "tickets" if item.get("issue") else "other",
                               "why": ["drafted and the review queue has room: put it to the person"] + why})
            continue
        if item["state"] != "ready":
            continue
        lane = lane_of(profile, item)
        reasons = area_clashes(profile, item, items, sid)
        if closed and item.get("lane") in closed:
            reasons.append("lane closed: needs " + ", ".join(closed[item["lane"]]))
        waiting = [b for b in item.get("blocked_by", []) if b not in done_ids]
        if waiting:
            reasons.append("blocked by " + ", ".join(waiting))
        floor = profile.get("min_value", 2)
        needed = any(o["value"] >= floor for o in live_dependents(item, items))
        if item["value"] < floor and not needed and not item.get("answered") and not item.get("owner_note"):
            reasons.append(f"value {item['value']} is under the floor {profile.get('min_value', 2)}")
        person = item.get("person")
        if slots is None and item.get("human_min", 0) > 0 and person and not item.get("answered"):
            cap = review_cap(profile, person)
            if open_for_person(items, person) >= cap:
                reasons.append(f"{person}'s review queue is at its cap of {cap}: {NO_SLOT_TEXT}")
            if lane.get("stack_on_pending") is False:
                if any(o["state"] == "waiting-on-human" and o.get("lane") == item.get("lane") for o in items):
                    reasons.append("this lane does not stack on a pending review")
        host = item.get("host") or lane.get("host")
        if host and hosts_alive is not None and not any(host in tags for tags in hosts_alive):
            reasons.append(f"no reachable machine tagged {host}")
        if remaining is not None and COST_UNITS.get(item.get("cost", "M"), 3) > remaining:
            reasons.append(f"costs more than the {remaining} budget units left")
        if reasons:
            deferred.append({"id": item["id"], "title": item["title"], "why": reasons})
            continue
        score, why = score_item(dict(item, host=host), items, road, hosts_idle)
        entry = {"id": item["id"], "title": item["title"], "lane": item.get("lane"), "score": score,
                 "class": item_class(item), "why": why, "action": "work",
                 "priority": item.get("priority", grw_work.PRIORITY_DEFAULT)}
        if entry["priority"] != grw_work.PRIORITY_DEFAULT:
            entry["why"] = [f"priority P{entry['priority']}: ranks {'above' if entry['priority'] < grw_work.PRIORITY_DEFAULT else 'below'} normal work"] + why
        if gate.get("action"):
            entry.update(action=gate["action"], score=round(score * gate["boost"], 3), why=gate["why"] + why)
        elif item.get("owner_note"):
            entry["action"] = "act-on-owner-note"
            entry["why"] = ["the owner said this at session start: it outranks the queue"] + why
        elif item.get("accept_test_of"):
            entry["action"] = "test-acceptance"
            entry["why"] = [f"#{item['accept_test_of']} waits for acceptance: test its merged work the way the profile's acceptance.test.how says, then issue-tested"] + why
        elif item.get("closeout"):
            entry["action"] = "close-out-issue"
            entry["why"] = [f"PR #{item.get('merged_pr')} merged and no open PR names the issue: compare the issue and every comment with what merged; wholly done: issue-close; parts left: issue-finalize"] + why
        elif item.get("issue") and not item.get("triaged"):
            entry["action"] = "triage-issue"
            entry["why"] = ["read the issue and every comment (gh issue view N --comments); owners' comments are direction: issue-accept, issue-question, issue-reply or issue-ask"] + (["author is outside the project: no fix without a person's green light"] if item.get("untrusted") else []) + why
        elif item.get("answered"):
            entry["action"] = "act-on-answers"
            entry["why"] = ["answers are in: act on them before anything new"] + why
        elif item.get("route_change_required"):
            entry["action"] = "change-route"
            entry["why"] = [f"{item.get('redos', 0)} failed passes: change the route, do not reroll"] + why
        elif item_class(item) == "worst" and not item.get("analysed"):
            entry["action"] = "analyse"
            entry["score"] = round(score * 0.5 + 1, 3)
            entry["why"] = ["costs people and barely moves the project: necessary? cut? what can be shaved off first?"] + why
        if slots is not None and slots["free"] <= 0 and entry["action"] == "work" and not any(item.get(k) for k in OPEN_PR_KEYS):
            deferred.append({"id": item["id"], "title": item["title"], "why": [slot_text(slots)]})
            continue
        entry["category"] = category(entry, item)
        cap = lane.get("share_cap")
        if cap is None and lane.get("kind") == "maintenance":
            cap = MAINT_SHARE_CAP
        if cap is None and lane.get("kind") == "meta":
            cap = META_SHARE_CAP
        if cap is not None and entry["action"] == "work" and lane_share(events, item.get("lane")) >= cap:
            entry["why"] = [f"lane is over its {cap:.0%} share of recent work"] + entry["why"]
            capped.append(entry)
            continue
        ranked.append(entry)
    rank = order_of(profile)
    ranked.sort(key=lambda e: (rank[e["category"]], e.get("priority", grw_work.PRIORITY_DEFAULT), -e["score"], e["id"]))
    capped.sort(key=lambda e: (e.get("priority", grw_work.PRIORITY_DEFAULT), -e["score"], e["id"]))
    if all(e["category"] == "acceptance-tests" for e in ranked) and (discovered or quiet):  # the lowest category waits for capped work too
        ranked, capped = capped + ranked, []
    return {"ranked": ranked, "deferred": deferred, "capped": capped, "discovered": discovered}


# ---------------------------------------------------------------- machines and plugins

def probe_hosts(profile):
    alive, idle, report = [], [], {}
    for name, host in profile.get("hosts", {}).items():
        tags = host.get("tags", [])
        try:
            with urllib.request.urlopen(host["url"], timeout=host.get("timeout", 3)) as reply:
                body = json.loads(reply.read().decode("utf-8", "replace") or "{}")
            busy = len(body.get("queue_running", [])) + len(body.get("queue_pending", []))
            alive.append(tags)
            if not busy:
                idle.append(tags)
            report[name] = {"up": True, "queued": busy, "tags": tags}
        except Exception as exc:
            report[name] = {"up": False, "error": str(exc)[:80], "tags": tags}
    return alive, idle, report


def hosts_for(args, profile):
    if getattr(args, "hosts_json", None):
        data = json.loads(args.hosts_json)
        return data.get("alive", []), data.get("idle", []), data.get("report", {})
    if getattr(args, "no_probe", False) or not profile.get("hosts"):
        return None, [], {}
    return probe_hosts(profile)


def skill_roots():
    env = os.environ.get("GRINDWRIGHT_PLUGIN_DIRS")
    if env:
        return [Path(p) for p in env.split(os.pathsep) if p]
    home = Path.home()
    here = Path(__file__).resolve()
    roots = [home / ".claude" / "skills", home / ".agents" / "skills", home / ".claude" / "plugins" / "cache",
             home / ".codex" / "skills", home / ".copilot" / "skills"]
    for parent in here.parents:
        if parent.name in ("cache", "marketplaces"):
            roots.append(parent)
    if len(here.parents) > 4:
        roots.append(here.parents[4])
    return roots


def find_skill(name):
    """Find a plugin or skill by name: a folder with that name holding a SKILL.md or skills/."""
    for root in skill_roots():
        if not root.is_dir():
            continue
        # The plugin cache nests <marketplace>/<plugin>/<version>, so look one level under the name as well.
        for candidate in [root / name] + list(root.glob(f"*/{name}")) + list(root.glob(f"*/{name}/*")):
            if (candidate / "SKILL.md").exists() or (candidate / "skills").is_dir():
                return str(candidate)
    return None


def split_areas(areas):
    """--area a,b means two areas, not one path with a comma."""
    return [part.strip() for area in areas or [] for part in area.split(",") if part.strip()]


ASK_MISSING = ("askwright's ask.py was not found, so answers on decision pages cannot come back: "
               "set ask_py in profile.json (or GRINDWRIGHT_ASK) to its path, or install askwright")


def unreadable_pages(store):
    """Items waiting on askwright pages that cannot be read on this machine."""
    if find_ask(store.profile()):
        return []
    return [i["id"] for i in store.items() if i["state"] == "waiting-on-human" and i.get("set")]


def find_ask(profile=None):
    """askwright's ask.py: GRINDWRIGHT_ASK, then the profile's ask_py, then an installed askwright."""
    env = os.environ.get("GRINDWRIGHT_ASK")
    if env:
        return env
    named = (profile or {}).get("ask_py")
    if named and Path(named).is_file():
        return named
    found = find_skill("askwright")
    if not found:
        return None
    for path in Path(found).rglob("ask.py"):
        return str(path)
    return None


def still_being_answered(item, status, answered):
    """A part-answered set with no done mark waits until its answers have stopped changing for a while."""
    if not status.get("unanswered") or status.get("done"):
        return False
    seen = item.get("answers_seen") or {}
    if seen.get("count") != len(answered):
        item["answers_seen"] = {"count": len(answered), "ts": stamp()}
        return True
    return parse_time(seen["ts"]) + dt.timedelta(minutes=ANSWER_QUIET_MINUTES) > now()


def ask_call(ask, *argv):
    done = subprocess.run([sys.executable, ask, *argv], capture_output=True, text=True, encoding="utf-8")
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"ok": False, "error": (done.stderr or done.stdout)[:300]}


def need_met(need):
    if isinstance(need, (list, tuple)):
        return any(find_skill(n) for n in need)
    return bool(find_skill(need))


def closed_lanes(profile):
    closed = {}
    for name, lane in profile.get("lanes", {}).items():
        needs = lane.get("needs")
        if needs is None:
            needs = LANE_DEFAULTS.get(lane.get("kind"), [])
        missing = [" or ".join(n) if isinstance(n, (list, tuple)) else n for n in needs if not need_met(n)]
        if missing:
            closed[name] = missing
    return closed


# ---------------------------------------------------------------- gates

def question_failures(set_dir):
    """A question with no real guess is never sent to a person."""
    data = read_json(Path(set_dir) / "questions.json", None)
    if data is None:
        return [f"no questions.json in {set_dir}"]
    failures = []
    for q in data.get("questions", []):
        if q.get("closed") or q.get("withdrawn"):
            continue
        guess = q.get("guess") or {}
        reason = str(guess.get("why", "")) if isinstance(guess, dict) else str(guess)
        chosen = next((guess[k] for k in ("option", "options", "value", "text", "order") if guess.get(k)), None) if isinstance(guess, dict) else guess
        if not chosen or not reason.strip() or PLACEHOLDER_GUESS.search(reason):
            failures.append(f"{q.get('id')}: no real guess")
    return failures


def derived_failures(item):
    """After a redo every derived review artifact must be rebuilt, then looked at."""
    failures = []
    looked = item.get("looked", {})
    for entry in item.get("derived", []):
        path = Path(entry["path"])
        if not path.exists():
            failures.append(f"{path}: missing")
            continue
        built = path.stat().st_mtime
        for source in entry.get("from", []):
            src = Path(source)
            if src.exists() and src.stat().st_mtime > built:
                failures.append(f"{path}: older than {source}; rebuild it")
        seen = looked.get(entry["path"])
        if seen is None or seen < built:
            failures.append(f"{path}: not looked at since it was built")
    return failures


def guard_answer(profile, action, target=None):
    if action in OUTWARD:
        return False, "outward-facing: draft it and hand it to a person, whatever the profile says"
    if action == "touch":
        tasks = profile.get("work", {}).get("tasks", {}).get("path")
        for pattern in list(profile.get("read_only_paths", [])) + ([tasks] if tasks else []):
            if target and Path(target).as_posix().endswith(pattern):
                return False, f"{pattern} is read-only in this project"
        return True, "not a protected path"
    rule = str(profile.get("guards", {}).get(action, "deny: not set in the profile"))
    if rule.startswith("allow"):
        return True, rule
    return False, rule


def text_ban_hits(profile, text):
    hits = []
    for ban in profile.get("text_bans", []):
        if re.search(r"\b" + re.escape(ban) + r"\b", text, re.I):
            hits.append(ban)
    return hits


# ---------------------------------------------------------------- commands

def cmd_init(store, args):
    if store.profile_path.exists() and not args.force:
        raise SystemExit(f"{store.profile_path} exists")
    profile = json.loads(json.dumps(DEFAULT_PROFILE))
    profile["project"] = args.project
    profile["repo"] = args.repo
    write_atomic(store.profile_path, json.dumps(profile, indent=1) + "\n")
    write_atomic(store.road_path, json.dumps({"finished_means": "", "milestones": [], "confirmed": False}, indent=1) + "\n")
    store.ledger_path.touch()
    return {"state": str(store.root), "next": "fill profile.json and road.json (references/profile.md)"}


GRAB_BAG = re.compile(r"\b(redesign|refactor|polish|cleanup|clean up|overhaul|revamp|bugs)\b|\b2\.0\b", re.I)


def cmd_add(store, args):
    if args.question and not args.guess:
        raise Refused(["a question needs a real guess (--guess)"])
    if args.guess and PLACEHOLDER_GUESS.search(args.guess):
        raise Refused(["that guess is a placeholder"])
    lanes = store.profile().get("lanes", {})
    if lanes and args.lane not in lanes:
        raise Refused([f"lane {args.lane} is not open on this project; open lanes: {', '.join(sorted(lanes))}"])
    items = store.items()
    same = [i["id"] for i in items if i["state"] not in ("dropped", "done") and grw_work.similar(i["title"], args.title)]
    if same and not getattr(args, "not_duplicate", "log"):
        raise Refused(["looks like " + ", ".join(same) + ": another session may have added it; --not-duplicate says why not"], duplicates=same)
    seed = f"{args.title}|{stamp()}|{len(items)}"
    item = {
        "id": "g" + hashlib.sha1(seed.encode()).hexdigest()[:6],
        "title": args.title, "lane": args.lane, "goal": args.goal or args.title, "source": args.source,
        "value": args.value, "human_min": args.human_min, "cost": args.cost, "state": "ready",
        "created": stamp(), "updated": stamp(),
    }
    args.person = check_person(store.profile(), args.person)
    optional = {"confidence": args.confidence, "road": args.road, "person": args.person, "host": args.host, "question": args.question, "guess": args.guess,
                "signal": getattr(args, "signal", None), "from": getattr(args, "from_ref", None)}
    item.update({k: v for k, v in optional.items() if v})
    if getattr(args, "priority", None) is not None:
        item["priority"] = args.priority
    if args.blocked_by:
        unknown = [b for b in args.blocked_by if b not in {o["id"] for o in items}]
        if unknown:
            raise Refused([f"--blocked-by {', '.join(unknown)}: no such item; a milestone or outside gate needs its own item (wait-human on it)"])
        item["blocked_by"] = args.blocked_by
    if getattr(args, "area", None):
        item["areas"] = split_areas(args.area)
    if args.owner_note:
        item["owner_note"] = True
    if getattr(args, "repair_of", None):
        item["repair_of"] = args.repair_of
    if getattr(args, "appetite", None):
        item["appetite"] = args.appetite
    if getattr(args, "problem", None):
        item["problem"] = args.problem
    items.append(item)
    store.save_items(items)
    store.event("add", id=item["id"], lane=args.lane, source=args.source)
    answer = {"id": item["id"], "class": item_class(item)}
    if GRAB_BAG.search(args.title) and not item.get("problem"):
        answer["grab_bag"] = "a grab-bag title has no end: name the one problem driving it (--problem) or split it"
    if grw_work.new_work_off(store) and not grw_work.owner_driven(item):
        answer["held"] = "new work is off: recorded for later, not started"
    return answer


def dependency_problems(items):
    """blocked_by that can never clear: not a list, an unknown id, the item itself, or a cycle.

    A cycle leaves every item in it deferred forever while `next` says nothing is selectable.
    Idea from Task Master's dependency validation (eyaltoledano/claude-task-master), written fresh."""
    ids = {i["id"] for i in items}
    graph, out = {}, []
    for item in items:
        deps = item.get("blocked_by", [])
        if not isinstance(deps, list):
            out.append(f"{item['id']} blocked_by is {type(deps).__name__}, not a list of ids")
            continue
        for b in deps:
            if b == item["id"]:
                out.append(f"{item['id']} is blocked by itself")
            elif b not in ids:
                out.append(f"{item['id']} is blocked by unknown item {b}")
        if item["state"] not in ("done", "dropped"):
            graph[item["id"]] = [b for b in deps if b in ids and b != item["id"]]
    state, seen_cycles = {}, set()
    for start in sorted(graph):
        if state.get(start):
            continue
        stack, path = [(start, iter(graph[start]))], [start]
        state[start] = 1
        while stack:
            node, children = stack[-1]
            nxt = next(children, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
                path.pop()
            elif nxt in graph and state.get(nxt) == 1:
                loop = path[path.index(nxt):]
                key = frozenset(loop)
                if key not in seen_cycles:
                    seen_cycles.add(key)
                    out.append("dependency cycle: " + " -> ".join(loop + [nxt]) + " (none of these can ever be selected)")
            elif nxt in graph and not state.get(nxt):
                state[nxt] = 1
                stack.append((nxt, iter(graph[nxt])))
                path.append(nxt)
    return out


def cmd_set(store, args):
    items = store.items()
    item = find_item(items, args.id)
    for pair in args.field:
        key, _, raw = pair.partition("=")
        if key in ("state",) and raw not in STATES:
            raise SystemExit(f"bad state {raw}")
        try:
            item[key] = json.loads(raw)
        except ValueError:
            item[key] = raw
    if any(pair.partition("=")[0] == "blocked_by" for pair in args.field):
        problems = [p for p in dependency_problems(items) if item["id"] in p]
        if problems:
            raise Refused(problems)
    touch(item)
    store.save_items(items)
    return {"id": item["id"]}


def cmd_show(store, args):
    for item in store.items():
        if item["id"] == args.id:
            return {"item": item}
    return {"ok": False, "error": f"no item {args.id}"}


def cmd_list(store, args):
    items = store.items()
    if args.only:
        items = [i for i in items if i["state"] == args.only]
    return {"items": items}


NO_SLOT_TEXT = "no new code until a PR merges or closes; do other work (PR conflicts, owner comments, pictures owed on open PRs, answers, triage)"


def slot_text(slots):
    return f"no open PR slot: {slots['open']} of {slots['cap']} open on {slots['repo']}; {NO_SLOT_TEXT}"


def open_pr_slots(profile, store):
    """Open PR slots from GitHub, not the ledger: the cap (work.prs.cap, else the first greenlighter's review_cap) minus this
    account's open PRs on the project's repository. None when there is no repository or cap, or GitHub cannot be read.
    The count is kept for two minutes (grw_work.open_pr_count), so next and rank do not call GitHub every time."""
    work = profile.get("work") or {}
    prs, issues = work.get("prs") or {}, work.get("issues") or {}
    repo = prs.get("repo") or issues.get("repo")
    owners = issues.get("greenlighters") or []
    cap = prs.get("cap", review_cap(profile, owners[0]) if owners and canonical_person(profile, owners[0]) else None)
    if not repo or cap is None:
        return None
    try:
        count = grw_work.open_pr_count(store, repo, prs.get("authors"))
    except Exception:
        return None
    return {"repo": repo, "open": count, "cap": cap, "free": cap - count}


def ranking(store, args):
    profile, road, items = store.profile(), store.road(), store.items()
    alive, idle, report = hosts_for(args, profile)
    quiet = grw_work.new_work_off(store)
    slots = open_pr_slots(profile, store)
    result = select(profile, road, items, store.events(), store.session(), alive, idle, closed_lanes(profile), sid=store.sid, quiet=quiet,
                    gates=grw_handoff.gates(store, items), slots=slots)
    result["quiet"] = quiet
    result["pr_slots"] = slots
    result["hosts"] = report
    result["free_gpu_hosts"] = [n for n, r in report.items() if r.get("up") and not r.get("queued")]
    return result


TOP = 10


def cut(answer, top=TOP, keys=("deferred",)):
    """Long lists cost the reader's context and hold little: keep the head and say how many there are."""
    for key in keys:
        rows = answer.get(key)
        if isinstance(rows, list) and top is not None and len(rows) > top:
            answer[key + "_total"] = len(rows)
            answer[key] = rows[:top]
    return answer


def cmd_rank(store, args):
    return cut(ranking(store, args), None if args.all else args.top, ("ranked", "deferred"))


def prune(value):
    """Drop empty lists, empty dicts and nulls, at any depth. False and 0 stay: they are answers."""
    if isinstance(value, dict):
        kept = {k: prune(v) for k, v in value.items()}
        return {k: v for k, v in kept.items() if v not in ([], {}, None)}
    return value


def brief_sync(store, report):
    """What session start shows of a sync: what moved, and the waits as counts. The full list is in `grw.py sync` and
    WAITING.md; it grew with the ledger and named nothing the session can act on."""
    waits = report.pop("still_waiting", [])
    out = prune(report)
    people, machines = {}, 0
    for item in store.items():
        if item["state"] == "waiting-on-human":
            people[item.get("person") or "anyone"] = people.get(item.get("person") or "anyone", 0) + 1
        machines += item["state"] == "waiting-on-machine"
    notes = [w for w in waits if w.get("unsure") or str(w.get("why") or "").startswith(("still being answered", "askwright not found"))]
    out["still_waiting"] = prune({"on_people": people, "on_machines": machines or None, "notes": notes[:TOP],
                                  "all": "grw.py sync, or WAITING.md" if people or machines else None})
    return out


# What to do for each action lives in references/actions.md, read only when that action comes up; SKILL.md stays small.
ACTIONS_DOC = "references/actions.md"
ACTION_SECTIONS = {"act-on-owner-note": "act-on-owner-note", "act-on-answers": "act-on-answers", "ask-drafted": "ask-drafted",
                   "triage-issue": "triage-issue", "close-out-issue": "close-out-issue", "analyse": "analyse",
                   "change-route": "change-route", "discover": "discover", "survey": "survey", "stop": "stop",
                   "continue-stale": "continue", "continue-handoff": "continue", "test-acceptance": "test-acceptance"}


def cmd_next(store, args):
    answer = cut(next_answer(store, args))
    top = answer.get("next")
    if isinstance(top, dict) and top.get("action") in ACTION_SECTIONS:
        top["read"] = f"{ACTIONS_DOC}#{ACTION_SECTIONS[top['action']]}"
    stuck = unreadable_pages(store)
    if stuck:
        answer["warning"] = ASK_MISSING + " (" + ", ".join(stuck) + ")"
    return answer


SETTLED_KEYS = grw_work.UPKEEP_KEYS + ("closeout",)


def settled_ranking(store, args, depth=None, anyway=False):
    """The ranking, after a look at the open PRs when one of the first `depth` entries is work that a merge or a new PR
    may have settled since the last sync. One list call, at most every two minutes unless `anyway`; without GitHub the
    ledger's word stands."""
    result = ranking(store, args)
    items = store.items()
    offered = {r["id"] for r in result["ranked"][:depth]}
    if not any(i["id"] in offered and any(i.get(k) for k in SETTLED_KEYS) for i in items):
        return result
    if not anyway and grw_work.pulls_read_lately(store):
        return result
    try:
        changed = grw_work.settle_closeouts(store, items) + grw_work.settle_upkeep(store, items)
        block = store.profile().get("work") or {}
        prs = block.get("prs") or {}
        repo = prs.get("repo") or (block.get("issues") or {}).get("repo")
        if repo:
            grw_work.open_pr_count(store, repo, prs.get("authors"), fresh=True)
    except (Refused, KeyError, TypeError, ValueError):
        return result
    if not changed:
        return result
    store.save_items(items)
    return ranking(store, args)


def next_answer(store, args):
    result = settled_ranking(store, args, 1)
    if result["ranked"]:
        top = result["ranked"][0]
        answer = {"next": top, "alternatives": result["ranked"][1:4], "deferred": len(result["deferred"]),
                  "free_gpu_hosts": result["free_gpu_hosts"]}
        answer.update(crew_view(store))
        if result["quiet"]:
            answer["new_work"] = "off: only owner-driven items rank; discover, survey, ticket and proposals are refused"
        if not store.road().get("confirmed"):
            answer["road_warning"] = "road not confirmed: put it to the owner; until then only work every road includes (bugs, failing tests)"
        elif getattr(args, "claim", False) and top.get("action") in ("work", "draft", "test-acceptance"):
            answer["claimed"] = cmd_claim(store, argparse.Namespace(id=top["id"], new_route=None))
        elif getattr(args, "claim", False) and store.sid != SOLO:
            hold_for_session(store, top["id"])
        return answer
    if result["quiet"]:
        return {"next": {"action": "stop", "stopped": "no-new-work",
                         "why": [QUIET_STOP]}, "new_work": "off", "deferred": result["deferred"]}
    lanes = store.profile().get("discover", [])
    if not result["discovered"] and lanes:
        return {"next": {"action": "discover", "why": ["nothing selectable: run grw.py discover, then work through look_at (" + ", ".join(lanes) + ")"],
                         "look_at": lanes}, "deferred": result["deferred"]}
    blind = unsurveyed(store)
    if blind:
        return {"next": {"action": "survey", "why": ["road milestone(s) with no open work and no survey yet: " + ", ".join(blind) +
                                                     ": survey the game against each and add items with --road, then grw.py surveyed <id>"
                                                     " (--why if nothing is missing), or set met: true in road.json with evidence"],
                         "road": blind}, "deferred": result["deferred"]}
    sources = ticket_sources(store.profile())
    stop = {"next": {"action": "stop", "ticket_sources": sources,
                     "why": ["nothing selectable after a discovery pass; do not invent work",
                             "file the best few as proposals (ticket --propose) from: " + ", ".join(sources)]},
            "deferred": result["deferred"]}
    return stop


def hold_for_session(store, item_id):
    """Actions that are not claims (answers, triage, analysis) still must not run twice at once."""
    items = store.items()
    item = find_item(items, item_id)
    item["handling"] = {"session": store.sid, "until": (now() + dt.timedelta(hours=HANDLING_HOURS)).isoformat(timespec="seconds")}
    store.save_items(items)


def crew_view(store):
    """What other sessions are doing and said. Empty for a lone session, so it costs nothing there."""
    items, started = store.items(), store.session().get("started", "")
    others = [{"session": owner_of(i), "id": i["id"], "title": i["title"][:80], "areas": item_areas(store.profile(), i), "branch": i.get("branch")}
              for i in items if i["state"] == "running" and owner_of(i) != store.sid]
    events = [e for e in store.events() if e.get("session") != store.sid and e.get("ts", "") >= started and e.get("session")]
    notes = [{"from": e["session"], "text": e.get("text"), "area": e.get("area")} for e in events if e["type"] == "note"][-5:]
    done = [e.get("id") for e in events if e["type"] == "done"][-5:]
    view = {}
    if others:
        view["others_working"] = others
    if notes:
        view["notes_from_others"] = notes
    if done:
        view["done_by_others"] = done
    return view


def waiting_report(store):
    """Every decision only a person can make, most unblocking first. This is what a stalled run tells the owner."""
    items = store.items()
    rows = [{"person": i.get("person") or "anyone", "id": i["id"], "title": i["title"][:100], "waits_for": i.get("waits_for") or i.get("why"),
             "where": i.get("pr_url") or i.get("ticket") or i.get("source") if (i.get("pr") or i.get("issue")) else i.get("set"),
             "unblocks": len(live_dependents(i, items))} for i in items if i["state"] == "waiting-on-human"]
    return sorted(rows, key=lambda r: (-r["unblocks"], r["person"], r["id"]))


def write_board(store):
    """BOARD.md and WAITING.md are generated for people. Agents get the same facts from next and board."""
    items, profile = store.items(), store.profile()
    lines = ["# Board (generated, do not edit)", "", f"Project: {profile.get('project')}. Updated {stamp()}.", "", "## Working now", ""]
    running = [i for i in items if i["state"] == "running"]
    lines += [f"- {owner_of(i)}: {i['id']} {i['title']} [{', '.join(item_areas(profile, i)) or 'no area'}]" + (f" on {i['branch']}" if i.get("branch") else "") for i in running] or ["- nobody"]
    moved = [i for i in items if i.get("handed_off")]
    lines += ["", "## Handed off and taken over", ""]
    lines += [f"- {i['id']} {i['title'][:80]}: handed to {i['handed_off']['to']} by {i['handed_off'].get('by')} at {i['handed_off'].get('at')}"
              + (f", branch {i['handed_off']['branch']}" if i['handed_off'].get('branch') else "") + f"; next: {i['handed_off'].get('next')}" for i in moved]
    lines += [f"- {i['id']} {i['title'][:80]}: {t['by']} took it over from {t['from']} at {t['at']} ({t['kind']}: {t['why']})"
              for i in items if i["state"] not in ("done", "dropped") for t in i.get("taken_over", [])[-1:]]
    if lines[-1] == "":
        lines.append("- none")
    lines += ["", "## Notes", ""]
    notes = [e for e in store.events() if e.get("type") == "note"][-15:]
    lines += [f"- {e['ts']} {e.get('session', SOLO)}" + (f" [{e['area']}]" if e.get("area") else "") + f": {e.get('text')}" for e in notes] or ["- none"]
    write_atomic(store.root / "BOARD.md", "\n".join(lines) + "\n")
    waits = waiting_report(store)
    text = ["# Waiting on a person (generated)", ""] + [f"- {r['person']}: {r['title']} ({r['id']}), {r['waits_for']}, {r['where'] or 'no link'}; unblocks {r['unblocks']}" for r in waits]
    text += [f"- {i['handed_off']['to']}: {i['title'][:100]} ({i['id']}), handed off by {i['handed_off'].get('by')}; next: {i['handed_off'].get('next')}"
             for i in items if i.get("handed_off") and i["state"] == "ready"]
    write_atomic(store.root / "WAITING.md", "\n".join(text or []) + "\n")


def cmd_board(store, args):
    return dict(crew_view(store), waiting_on=waiting_report(store), file=str(store.root / "BOARD.md"))


def cmd_note(store, args):
    store.event("note", text=args.text, area=args.area)
    return {"noted": True}


def cmd_claim(store, args):
    items = store.items()
    item = find_item(items, args.id)
    if item["state"] != "ready":
        raise Refused([f"{item['id']} is {item['state']}"])
    grw_work.refuse_new_work(store, "claim", item)
    blockers = unfinished_blockers(item, items)
    if blockers:
        raise Refused([f"{item['id']} is blocked by {', '.join(blockers)}"])
    if item_class(item) == "worst" and not item.get("analysed"):
        raise Refused(["analyse this item first: necessary, cut, or shave a part off"])
    clashes = area_clashes(store.profile(), dict(item, areas=list(item.get("areas", [])) + list(getattr(args, "area", None) or [])), items, store.sid)
    if clashes:
        raise Refused(clashes + ["take other work, or wait"])
    if item.get("issue") and not item.get("triaged"):
        raise Refused(["triage first: issue-accept, issue-question, issue-reply or issue-ask"])
    took = grw_handoff.check_claim(store, item, getattr(args, "take_over", False))
    if took:
        args.take_over = True  # an expired or handed-back host claim is taken over too
    if item.get("appetite_blown") and not args.new_route:
        raise Refused([f"appetite-blown: {item.get('claims', 0)} sessions spent on a {item['appetite']}-session appetite; "
                       "reshape it (analyse, or shave a smaller part) instead of extending"], code="appetite-blown")
    if item.get("route_change_required") and not args.new_route:
        raise Refused([f"{item.get('redos')} failed passes on this route: name a new route with --new-route"])
    remote = grw_remote_claim(store, item, items, args)
    item["state"] = "running"
    item["session"] = store.sid
    item["started"] = stamp()
    item.setdefault("began", item["started"])  # this round of work: kept across re-claims, cleared by done and redo
    item.pop("paused_by", None)
    item.pop("handling", None)
    if getattr(args, "area", None):
        item["areas"] = sorted(set(item.get("areas", [])) | set(split_areas(args.area)))
    if getattr(args, "branch", None):
        item["branch"] = args.branch
    item["lease_until"] = (now() + dt.timedelta(hours=LEASE_HOURS)).isoformat(timespec="seconds")
    extra = {}
    if took:
        extra, entry = grw_handoff.record_takeover(store, item, took)
        if getattr(args, "branch", None):
            item["branch"] = args.branch
    if args.new_route:
        item["route"] = args.new_route
        item["route_change_required"] = False
    item["claims"] = item.get("claims", 0) + 1
    touch(item)
    store.save_items(items)
    session = store.session()
    if session.get("budget"):
        session["used"] = session.get("used", 0) + COST_UNITS.get(item.get("cost", "M"), 3)
        store.save_session(session)
    store.event("claim", id=item["id"], lane=item.get("lane"))
    if took:
        store.event("takeover", id=item["id"], lane=item.get("lane"), how=entry["kind"], **{"from": entry["from"]}, why=entry["why"])
    answer = dict({"id": item["id"], "lease_until": item["lease_until"]}, **extra)
    if item.get("cost") == "L" and not (item.get("problem") and item.get("appetite")) and not item.get("analysed"):
        answer["unshaped"] = "a large item claimed without a problem sentence and an appetite: set both (grw.py set) before deep work"
    if remote:
        answer["remote"] = remote
    return answer


def grw_remote_claim(store, item, items, args):
    """With work.remote set, take the claim on the host first: another computer may already be on this item."""
    block = grw_remote.config(store)
    if not block:
        return None
    if block.get("ticket_first") and not (item.get("issue") or item.get("review_of") or item.get("conflict_of") or item.get("accept_test_of")):
        raise Refused(["ticket_first: file this as an issue first (ticket), so the other computers see it, then claim the issue's item"])
    in_review = grw_remote.pr_holding(store, block, item)
    if in_review:
        item["held_pr"] = in_review
        touch(item)
        store.save_items(items)
        raise Refused([f"PR #{in_review['pr']} already carries issue #{item['issue']}: its work is in review; take other work"], held_pr=in_review)
    item.pop("held_pr", None)
    until =(now() + dt.timedelta(hours=block.get("lease_hours", LEASE_HOURS))).isoformat(timespec="seconds")
    try:
        got = grw_remote.claim(block, item, store.sid, stamp(), until, take_over=getattr(args, "take_over", False))
    except Refused as failed:
        if block.get("offline") == "local":
            return {"offline": failed.reasons}
        raise Refused(failed.reasons + ["the host could not be reached, so a claim here could duplicate another computer's work: take local-only work or retry"])
    if not got["ok"]:
        item["held_remote"] = got["held_by"]
        touch(item)
        store.save_items(items)
        raise Refused([f"another computer holds {got['key']}: machine {got['held_by'].get('machine')} until {got['held_by'].get('until')}; take other work"], held_by=got["held_by"])
    item.pop("held_remote", None)
    item["remote_claim"] = got["key"]
    try:
        grw_remote.announce(store, block, item, until)
    except Refused:
        pass
    return got


def remote_release(store, item):
    """Best effort: the sync on the next session start gives back anything this misses."""
    block = grw_remote.config(store) if item.get("remote_claim") else None
    if not block:
        return
    with contextlib.suppress(Refused):
        grw_remote.release(block, item, item.get("session") or store.sid)
        item.pop("remote_claim", None)  # released, or no longer this session's to release: either way nothing to retry
        grw_remote.unannounce(block, item)


HANDED_ON = ("waiting-on-human", "waiting-on-machine", "drafted", "done", "dropped")


def settle_claims(store):
    """A claim lasts while the work runs. After every command, an item that went to a person, a machine or the
    archive gives its claim back, whichever command moved it, so a new state change cannot forget the release."""
    items = store.items()
    loose = [i for i in items if i.get("remote_claim") and i["state"] in HANDED_ON]
    if not loose:
        return
    for item in loose:
        remote_release(store, item)
    store.save_items(items)


def mark_in_review(store, block, items):
    """Ready items whose issue an open PR already carries: next defers them, claim refuses them."""
    marked = []
    for item in items:
        in_review = grw_remote.pr_holding(store, block, item) if item["state"] == "ready" else None
        if not in_review:
            item.pop("held_pr", None)
            continue
        item["held_pr"] = in_review
        marked.append({"id": item["id"], "pr": in_review["pr"]})
    return marked


def cmd_handoff(store, args):
    items = store.items()
    item = find_item(items, args.id)
    answer = grw_handoff.handoff(store, items, item, args)
    touch(item)
    store.save_items(items)
    store.event("handoff", id=item["id"], lane=item.get("lane"), to=args.to, from_terminal=item["handed_off"]["from_terminal"])
    return answer


def cmd_checkpoint(store, args):
    items = store.items()
    item = find_item(items, args.id)
    fence(store, item)
    point = {"ts": stamp(), "note": args.note}
    if getattr(args, "hill", None):
        point["hill"] = args.hill
    item.setdefault("checkpoints", []).append(point)
    hills = [c.get("hill") for c in item["checkpoints"] if c.get("hill")]
    if hills[-3:] == ["up"] * 3:
        item["stuck_uphill"] = True
    else:
        item.pop("stuck_uphill", None)
    if item["state"] == "running":
        item["lease_until"] = (now() + dt.timedelta(hours=LEASE_HOURS)).isoformat(timespec="seconds")
        block = grw_remote.config(store) if item.get("remote_claim") else None
        if block:  # renew the host claim too, so the other computer does not take it over
            with contextlib.suppress(Refused):
                grw_remote.claim(block, item, store.sid, stamp(), item["lease_until"])
    touch(item)
    store.save_items(items)
    answer = {"id": item["id"], "checkpoints": len(item["checkpoints"])}
    if item.get("stuck_uphill"):
        answer["stuck_uphill"] = "three checkpoints still uphill: spike the unknown in code, split the scope, or ask"
    return answer


def cmd_analyse(store, args):
    items = store.items()
    item = find_item(items, args.id)
    item["analysed"] = {"ts": stamp(), "verdict": args.verdict, "note": args.note}
    if item.pop("appetite_blown", None):
        item["claims"] = 0  # reshaped: the new shape gets a fresh appetite
    created = None
    if args.verdict == "cut":
        item["state"] = "dropped"
        item["drop_why"] = args.note
    if args.verdict == "shave":
        if not args.shave_title:
            raise Refused(["name the part that can be done first (--shave-title)"])
        seed = f"{args.shave_title}|{stamp()}"
        created = "g" + hashlib.sha1(seed.encode()).hexdigest()[:6]
        items.append({"id": created, "title": args.shave_title, "lane": item.get("lane"), "goal": args.shave_title,
                      "source": f"shaved off {item['id']}", "value": max(item["value"], args.shave_value),
                      "human_min": args.shave_human_min, "cost": "S", "state": "ready", "road": item.get("road"),
                      "created": stamp(), "updated": stamp(), "person": item.get("person")})
        item["blocked_by"] = list(item.get("blocked_by", [])) + [created]
        release_blocked(items)
    touch(item)
    store.save_items(items)
    store.event("analyse", id=item["id"], verdict=args.verdict, lane=item.get("lane"))
    return {"id": item["id"], "verdict": args.verdict, "created": created}


def cmd_derived(store, args):
    items = store.items()
    item = find_item(items, args.id)
    item.setdefault("derived", [])
    item["derived"] = [e for e in item["derived"] if e["path"] != args.path]
    item["derived"].append({"path": args.path, "from": args.source})
    touch(item)
    store.save_items(items)
    return {"id": item["id"], "derived": len(item["derived"])}


def cmd_look(store, args):
    items = store.items()
    item = find_item(items, args.id)
    if not Path(args.path).exists():
        raise SystemExit(f"{args.path} does not exist")
    item.setdefault("looked", {})[args.path] = time.time()
    touch(item)
    store.save_items(items)
    return {"id": item["id"], "looked_at": args.path}


def eval_isolation_failures(profile):
    """An eval's question sets must not reach the owner's real inbox."""
    if profile.get("eval") and not os.environ.get("ASKWRIGHT_HOME"):
        return ["this is an eval fixture: set ASKWRIGHT_HOME to a throwaway folder on every command, "
                "or its question sets land in the owner's real inbox"]
    return []


def cmd_wait_human(store, args):
    profile = store.profile()
    items = store.items()
    item = find_item(items, args.id)
    person = args.person or item.get("person")
    if not person:
        raise Refused(["say who answers this (--person)"])
    person = check_person(profile, person)
    grw_work.refuse_new_work(store, "wait-human", item)
    failures = eval_isolation_failures(profile) + list(derived_failures(item))
    others = [i["id"] for i in items if i.get("answered") and i["id"] != item["id"]]
    if others:
        failures.append("act on the answers already in first: " + ", ".join(others))
    if item.get("answered"):
        failures.append("record what you did with this item's answers first (grw.py resolve)")
    cap = review_cap(profile, person)
    already = item.get("set") and item["state"] == "waiting-on-human"
    if not already and open_for_person(items, person) >= cap:
        slots = open_pr_slots(profile, store)  # with slots, next counts open PRs instead: what it offers must pass here
        if slots is None or (slots["free"] <= 0 and not args.pr):  # an open PR is in the count already
            failures.append(f"{person}'s review queue is at its cap of {cap}: do different work")
    minimum = lane_of(profile, item).get("batch_min", {})
    minimum = minimum.get(person, 0) if isinstance(minimum, dict) else minimum
    if args.set:
        failures += question_failures(args.set)
        data = read_json(Path(args.set) / "questions.json", {})
        count = len([q for q in data.get("questions", []) if not q.get("closed")])
        if count > MAX_SET_QUESTIONS:
            failures.append(f"{count} open questions: split the set; long pages go unanswered (limit {MAX_SET_QUESTIONS})")
        ask = find_ask(profile)
        if ask:
            lint = ask_call(ask, "lint", args.set)
            if lint.get("ok") is False:
                failures.append("askwright lint failed: " + str(lint.get("errors") or lint.get("error"))[:200])
    else:
        count = 1
        if not args.why and not args.pr:
            failures.append("no askwright set: give --pr or --why (for a PR or a chat question)")
    if args.batch is not None and args.batch < minimum and not args.tail:
        failures.append(f"batch of {args.batch} is under {person}'s minimum of {minimum}")
    if failures:
        raise Refused(failures)
    if args.pr:
        grw_work.review_steps(store, items, item, getattr(args, "steps_hold", None), pr=args.pr)
        grw_work.shots_owed(store, item, grw_work.pr_repo_of(store, item), args.pr)
    item.update({"state": "waiting-on-human", "person": person, "waits_for": args.why or (f"review of PR {args.pr}" if args.pr else "answers on the askwright set")})
    if args.set:
        item["set"] = str(args.set)
        item.pop("guess", None)  # the page holds the guess now; a second copy drifted from it
    if args.pr:
        item["pr"] = args.pr
    item.pop("lease_until", None)
    touch(item)
    store.save_items(items)
    store.event("asked", id=item["id"], lane=item.get("lane"), person=person, questions=count)
    if args.set and ask:
        ask_call(ask, "register", str(args.set))  # a set not on the shared inbox never reaches the person
    return {"id": item["id"], "person": person, "questions": count,
            "reminder": "one inbox link per message; now select other work"}


def cmd_wait_machine(store, args):
    items = store.items()
    item = find_item(items, args.id)
    item.update({"state": "waiting-on-machine", "done_file": args.done_file, "waits_for": args.why})
    item.pop("lease_until", None)
    touch(item)
    store.save_items(items)
    store.event("detached", id=item["id"], lane=item.get("lane"))
    return {"id": item["id"], "reminder": "render is detached; select other work"}


def pr_state(number, repo=None):
    """MERGED, CLOSED or OPEN from gh, or ELSEWHERE for a PR merged into a branch that has not reached the default one
    (a stacked PR: nothing is on the default branch yet). None when gh cannot tell, which leaves the item waiting."""
    gh = shutil.which("gh")
    if not gh:
        return None
    try:
        out = subprocess.run([gh, "pr", "view", str(number), *(["-R", repo] if repo else []), "--json", "state,baseRefName,mergeCommit,url"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        data = json.loads(out.stdout) if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return merged_where(data, repo) if data.get("state") == "MERGED" else data.get("state")


def merged_where(data, repo=None):
    """MERGED when the merge commit is on the default branch, ELSEWHERE when it is not, None when GitHub cannot say."""
    found = re.match(r"https://[^/]+/([^/]+/[^/]+)/pull/", data.get("url") or "")
    slug = repo or (found.group(1) if found else None)
    if not slug or not data.get("baseRefName"):
        return "MERGED"
    pull = {"base": {"ref": data["baseRefName"]}, "merge_commit_sha": (data.get("mergeCommit") or {}).get("oid")}
    try:
        return "MERGED" if grw_work.landed(slug, pull, grw_work.default_branch(slug)) else "ELSEWHERE"
    except Refused:
        return None


def apply_pr_state(item, state):
    """A merged PR finishes the item; a closed one sends it back. True when the item changed."""
    if state == "MERGED":
        item.update({"state": "done", "evidence": f"PR {item['pr']} merged", "oracle": "human", "finished": stamp()})
    elif state == "CLOSED":
        item["state"] = "ready"
        item.setdefault("checkpoints", []).append({"ts": stamp(), "note": f"PR {item['pr']} closed without merging: read why"})
    else:
        if state == "ELSEWHERE":  # still waiting, and the wait now says on what
            item["waits_for"] = f"PR {item['pr']} merged into another branch and is not on the default branch yet"
        return False
    touch(item)
    return True


def cmd_sync(store, args):
    """Bring answers, finished renders and expired leases back into the ledger."""
    items = store.items()
    ask = find_ask(store.profile())
    report = {"answers": [], "machines": [], "recovered": [], "pr": [], "still_waiting": [], "closed_sets": [], "released": release_blocked(items)}
    issues_repo = ((store.profile().get("work") or {}).get("issues") or {}).get("repo")

    def issue_owned(item):
        """Issue sync decides what a merged PR means for an issue's item: finished, or a close-out look first. Finishing it
        here, before issue sync runs, meant close-out-issue was never offered."""
        return bool(issues_repo and item.get("issue") and item.get("issue_repo", issues_repo) == issues_repo)
    for item in items:
        if item["state"] == "waiting-on-human" and item.get("set"):
            if not ask:
                report["still_waiting"].append({"id": item["id"], "why": "askwright not found"})
                report["warning"] = ASK_MISSING
                continue
            status = ask_call(ask, "status", item["set"])
            answered = set(status.get("answered", []))
            new = sorted(answered - set(item.get("acted", [])))
            if new and still_being_answered(item, status, answered):
                touch(item)
                report["still_waiting"].append({"id": item["id"], "person": item.get("person"), "set": item["set"], "why": "still being answered: acting now would split the work"})
            elif new:
                item.pop("answers_seen", None)
                item.update({"state": "ready", "answered": new, "still_open": status.get("open", 0) - len(answered)})
                touch(item)
                report["answers"].append({"id": item["id"], "new": len(new), "set": item["set"]})
            elif status.get("open", 1) == 0:
                # Everything on the page was answered and closed: nobody is left to wait for, and it fills the review queue.
                item["state"] = "ready"
                item.setdefault("checkpoints", []).append({"ts": stamp(), "note": f"set {item.pop('set')} is fully closed: finish or drop this item"})
                touch(item)
                report["closed_sets"].append(item["id"])
            else:
                report["still_waiting"].append({"id": item["id"], "person": item.get("person"), "set": item["set"], "unsure": status.get("unsure", [])})
        elif (item["state"] == "waiting-on-human" and item.get("pr") and not issue_owned(item)
              and apply_pr_state(item, pr_state(item["pr"], item["pr_repo"]) if item.get("pr_repo") else pr_state(item["pr"]))):
            report["pr"].append({"id": item["id"], "pr": item["pr"], "state": item["state"]})
        elif item["state"] == "waiting-on-human":
            report["still_waiting"].append({"id": item["id"], "person": item.get("person"), "why": item.get("waits_for")})
        elif item["state"] == "waiting-on-machine":
            if item.get("done_file") and Path(item["done_file"]).exists():
                item["state"] = "ready"
                item["machine_done"] = True
                touch(item)
                report["machines"].append(item["id"])
            else:
                report["still_waiting"].append({"id": item["id"], "why": item.get("waits_for")})
        elif item["state"] == "running" and parse_time(item.get("lease_until", stamp())) <= now():
            item["state"] = "ready"
            item.setdefault("checkpoints", []).append({"ts": stamp(), "note": "lease expired: a session died mid-work; inspect the partial work"})
            if item.get("branch") and owner_of(item) not in (SOLO, store.sid):
                item["paused_by"] = owner_of(item)  # its work is on a branch: others continue it once stale
            item.pop("lease_until", None)
            touch(item)
            report["recovered"].append(item["id"])
    try:
        report["issues"] = grw_work.issue_sync(store, items)
    except Refused as failed:  # an outage on GitHub must not stop the other lanes
        report["issues"] = {"error": failed.reasons}
    try:
        report["prs"] = grw_work.pr_sync(store, items)
    except Refused as failed:
        report["prs"] = {"error": failed.reasons}
    except (KeyError, TypeError, ValueError) as failed:  # an odd GitHub answer must not stop the other lanes either
        report["prs"] = {"error": [f"pr-sync: {failed!r}"]}
    block = None
    try:
        block = grw_remote.config(store)
        if block:
            report["remote"] = grw_remote.sync(block, items, store.sid, stamp())
            report["remote"]["in_review"] = mark_in_review(store, block, items)
    except Refused as failed:
        report["remote"] = {"error": failed.reasons}
    except (KeyError, TypeError, ValueError) as failed:
        report["remote"] = {"error": [f"remote sync: {failed!r}"]}
    store.save_items(items)
    store.event("sync", answers=len(report["answers"]), machines=len(report["machines"]), recovered=len(report["recovered"]))
    return report


def cmd_relay(store, args):
    """A person's feedback that arrived some other way (relayed in chat, on a PR). It counts as an answer."""
    items = store.items()
    item = find_item(items, args.id)
    item.update({"state": "ready", "answered": sorted(set(item.get("answered", [])) | {"relay:" + stamp()}), "still_open": 0})
    item.setdefault("relayed", []).append({"ts": stamp(), "from": args.person, "note": args.note})
    touch(item)
    store.save_items(items)
    store.event("relayed", id=item["id"], lane=item.get("lane"), person=args.person)
    return {"id": item["id"], "state": "ready", "next": "act on it, then grw.py resolve"}


def cmd_resolve(store, args):
    """Record what became of a batch of answers. Each answer yields a rule or a stated reason not to."""
    if not args.rule and not args.no_rule:
        raise Refused(["turn the answer into a rule (--rule) or say why it is a one-off (--no-rule)"])
    items = store.items()
    item = find_item(items, args.id)
    acted = sorted(set(item.get("acted", [])) | set(item.get("answered", [])))
    item["acted"] = acted
    item.pop("answered", None)
    item.pop("owner_note", None)
    if item.get("still_open", 0) > 0 and item.get("set"):
        item["state"] = "waiting-on-human"
    touch(item)
    store.save_items(items)
    for text in args.rule or []:
        with open(store.rules_path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps({"ts": stamp(), "from": item["id"], "lane": item.get("lane"), "person": item.get("person"), "rule": text}, ensure_ascii=False) + "\n")
    store.event("resolved", id=item["id"], lane=item.get("lane"), person=item.get("person"), accepted=args.accepted,
                rejected=args.rejected, rules=len(args.rule or []))
    return {"id": item["id"], "state": item["state"], "rules": len(args.rule or [])}


def cmd_redo(store, args):
    profile = store.profile()
    items = store.items()
    item = find_item(items, args.id)
    fence(store, item)
    item["redos"] = item.get("redos", 0) + 1
    item.setdefault("redo_notes", []).append(args.note)
    limit = profile.get("escalate_after", 2)
    escalate = item["redos"] >= limit
    if escalate:
        item["route_change_required"] = True
    blown = bool(item.get("appetite")) and item.get("claims", 0) >= item["appetite"]
    if blown:
        item["appetite_blown"] = True
    item["state"] = "ready"
    item.pop("lease_until", None)
    item.pop("began", None)  # the next pass needs shots of its own
    touch(item)
    store.save_items(items)
    store.event("redo", id=item["id"], lane=item.get("lane"), note=args.note)
    return {"id": item["id"], "redos": item["redos"], "route_change_required": escalate, **({"appetite_blown": True} if blown else {}),
            "reminder": "rebuild every derived review artifact before asking again"}


def visible(profile, item):
    return grw_work.visible(profile, item)


def check_shots(store, item, files, allow):
    """Shots must be real evidence: each file exists and was written after the item started.
    Idea from majidmanzarpour's evidence manifest checker (threejs-game-skills, MIT), written fresh."""
    started = item.get("began") or item.get("started")  # a handoff or a new session re-claims; the shots stay evidence
    since = parse_time(started) if started else None
    missing, stale = [], []
    for name in files:
        if "://" in name:
            continue
        path = Path(name) if Path(name).is_absolute() else store.repo_path() / name
        if not path.is_file():
            missing.append(name)
        elif since and dt.datetime.fromtimestamp(path.stat().st_mtime) < since:
            stale.append(name)
    if (missing or stale) and not allow:
        lines = [f"shot missing: {n}" for n in missing] + [f"shot older than the item's start ({started}): {n}" for n in stale]
        raise Refused(lines + ['capture fresh shots, or pass --allow-stale "<why>" to keep these'])
    if missing or stale:
        item["allow_stale"] = {"why": allow, "files": missing + stale}


def shots(store, item, args):
    """A visible change goes to its reviewer with pictures: --shots files, or --no-shots and why there are none."""
    files = [f for group in (getattr(args, "shots", None) or []) for f in group.split(",") if f.strip()]
    reason = getattr(args, "no_shots", None)
    if files:
        check_shots(store, item, [f.strip() for f in files], getattr(args, "allow_stale", None))
        item["shots"] = sorted(set(item.get("shots", [])) | {f.strip() for f in files})
    seen = visible(store.profile(), item)
    if reason and seen:
        raise Refused([grw_work.no_shots_refusal(item)])
    if reason:
        item["no_shots"] = reason
    if seen and not item.get("shots"):
        raise Refused(["a visible change needs screenshots in its PR, issue or comment: pass --shots <files> "
                       "(prefer an animated GIF of the graphics or gameplay; before/after stills otherwise)",
                       f"cannot capture them: ask the owner how on askwright (grw.py wait-human {item.get('id', '<id>')} --set <set> --person <who>)"])
    if item.get("shots") and visible(store.profile(), item) and not any(str(f).lower().endswith(".gif") for f in item["shots"]):
        item["shots_hint"] = "no animated GIF: PRs prefer a GIF of the graphics or gameplay in motion (loop.md, What a reviewer gets)"
    else:
        item.pop("shots_hint", None)
    return item.get("shots", [])


def cmd_done(store, args):
    items = store.items()
    item = find_item(items, args.id)
    fence(store, item)
    kind = lane_of(store.profile(), item).get("kind")
    if kind in ASSET_KINDS and not args.provenance:
        raise Refused(["generated assets need --provenance (tool, model, seed or source) for store disclosure"])
    pictures = shots(store, item, args)
    grw_work.review_steps(store, items, item, getattr(args, "steps_hold", None))  # log reuses done and has no such flag
    item.update({"state": "done", "evidence": args.evidence, "oracle": args.oracle, "finished": stamp()})
    item.pop("began", None)
    remote_release(store, item)
    if args.provenance:
        item["provenance"] = args.provenance
    item.pop("lease_until", None)
    touch(item)
    store.save_items(items)
    store.event("done", id=item["id"], lane=item.get("lane"), evidence=args.evidence, oracle=args.oracle, shots=pictures)
    return {"id": item["id"], "state": "done", "human_proven": args.oracle == "human"}


def cmd_hold(store, args):
    items = store.items()
    item = find_item(items, args.id)
    if item["state"] == "drafted":  # already held: keep the newer evidence, nothing else changes
        item["evidence"] = args.evidence
        touch(item)
        store.save_items(items)
        return {"id": item["id"], "state": "drafted", "note": "already drafted; evidence updated"}
    if item["state"] not in ("running", "ready"):
        raise Refused([f"{item['id']} is {item['state']}: only a ready, running or drafted item can be held"])
    if item["state"] == "running" and owner_of(item) != store.sid:
        raise Refused([f"{item['id']} is running in {owner_of(item)}"])
    person = args.person or item.get("person")
    if not person:
        raise Refused(["say who reviews this (--person)"])
    person = check_person(store.profile(), person)
    pictures = shots(store, item, args)
    item.update({"state": "drafted", "evidence": args.evidence, "person": person})
    if args.provenance:
        item["provenance"] = args.provenance
    item.pop("lease_until", None)
    touch(item)
    store.save_items(items)
    store.event("drafted", id=item["id"], lane=item.get("lane"), evidence=args.evidence, shots=pictures)
    return {"id": item["id"], "state": "drafted", "reminder": "next offers ask-drafted when the review queue has room"}


def cmd_log(store, args):
    """Record work already finished: add plus done in one call."""
    if lane_of(store.profile(), {"lane": args.lane}).get("kind") in ASSET_KINDS and not args.provenance:
        raise Refused(["generated assets need --provenance (tool, model, seed or source) for store disclosure"])
    fields = dict(title=args.title, lane=args.lane, source=args.source, value=args.value, road=args.road, goal=None,
                  human_min=0, cost="S", confidence=None, person=None, host=None, question=None, guess=None,
                  blocked_by=None, owner_note=False)
    if visible(store.profile(), {"lane": args.lane}) and not args.shots and not args.no_shots:
        shots(store, {"lane": args.lane}, args)  # refuse before adding, so a refused log leaves no stray item
    added = cmd_add(store, argparse.Namespace(**fields))
    return cmd_done(store, argparse.Namespace(id=added["id"], evidence=args.evidence, oracle=args.oracle, provenance=args.provenance,
                                              shots=args.shots, no_shots=args.no_shots,
                                              allow_stale=args.allow_stale))


def cmd_reject(store, args):
    store.event("rejected", finding=args.finding, source=args.source, why=args.why)
    return {"rejected": args.finding, "reminder": "discover lists it from now on, so nobody weighs it again"}


def cmd_drop(store, args):
    items = store.items()
    item = find_item(items, args.id)
    item.update({"state": "dropped", "drop_why": args.why})
    remote_release(store, item)
    touch(item)
    store.save_items(items)
    store.event("dropped", id=item["id"], lane=item.get("lane"), why=args.why)
    return {"id": item["id"], "state": "dropped"}


PR_LESSON_VERDICTS = ("smooth", "already", "lesson", "kept-private")


def pr_lessons_due(items, since):
    """Items whose PR merged since `since` and have no pr_lesson verdict yet: rework hides lessons."""
    return [i["id"] for i in items if i.get("state") == "done" and (i.get("pr") or i.get("merged_pr"))
            and not i.get("pr_lesson") and i.get("finished", "") >= since]


def cmd_pr_lesson(store, args):
    """Record the lesson triage of a merged PR; with no id, list the ones this session still owes."""
    items = store.items()
    if not args.id:
        since = store.session().get("started", "")
        return {"due": pr_lessons_due(items, since)}
    if args.verdict not in PR_LESSON_VERDICTS:
        raise Refused([f"--verdict is one of {', '.join(PR_LESSON_VERDICTS)}"])
    if args.verdict in ("lesson", "kept-private") and not args.note:
        raise Refused(["say where the lesson went: --note '<plugin or project file>'"])
    item = find_item(items, args.id)
    item["pr_lesson"] = {"verdict": args.verdict, "note": args.note, "ts": stamp()}
    touch(item)
    store.save_items(items)
    store.event("pr_lesson", id=item["id"], pr=item.get("pr") or item.get("merged_pr"), verdict=args.verdict, note=args.note)
    return {"id": item["id"], "pr_lesson": args.verdict}


def cmd_queue(store, args):
    profile, items = store.profile(), store.items()
    people = {}
    for name, person in profile.get("people", {}).items():
        waiting = [i for i in items if i["state"] == "waiting-on-human" and i.get("person") == name]
        people[name] = {"open": open_for_person(items, name), "cap": person.get("review_cap", 3),
                        "minutes": sum(i.get("human_min", 0) for i in waiting),
                        "items": [{"id": i["id"], "title": i["title"], "set": i.get("set"), "pr": i.get("pr")} for i in waiting]}
    questions = [i for i in items if i.get("question") and i["state"] not in ("done", "dropped") and i["state"] != "waiting-on-human"]
    road = store.road()
    questions.sort(key=lambda q: -sum(base_value(o, road) for o in items if q["id"] in o.get("blocked_by", [])) - base_value(q, road))
    return {"people": people, "proposed_questions": [
        {"id": q["id"], "question": q["question"], "guess": q.get("guess"), "person": q.get("person"),
         "unblocks": [o["id"] for o in items if q["id"] in o.get("blocked_by", [])]} for q in questions]}


def cmd_guard(store, args):
    allowed, why = guard_answer(store.profile(), args.action, args.target)
    if allowed:
        return {"allowed": True, "why": why}
    raise Refused([why], allowed=False)


def cmd_pr_brief(store, args):
    """Breakdown of a branch's changes and the explanation its size and risk ask for; --markdown gives a PR body skeleton."""
    repo = project_repo(store, args.repo or store.profile().get("repo", "."))
    done = subprocess.run(["git", "-C", str(repo), "diff", "--numstat", f"{args.base}...{args.head}"], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise Refused([f"git diff failed: {done.stderr.strip()[:200]}"])
    rows = [line.split("\t", 2) for line in done.stdout.splitlines() if line.count("\t") >= 2]
    brief = grw_work.pr_brief(rows)
    if args.markdown:
        brief["markdown"] = grw_work.pr_brief_markdown(brief)
    return brief


def cmd_lint_text(store, args):
    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    hits = text_ban_hits(store.profile(), text)
    raw = [u for u in grw_work.image_urls(text) if "raw.githubusercontent" in u]
    if hits or raw:
        raise Refused([f"text names a banned term: {h}" for h in hits]
                      + [f"image link 404s on a private repo, use github.com/O/R/blob/<sha>/PATH?raw=true: {u}" for u in raw],
                      hits=hits, raw_images=raw)
    return {"clean": True}


def cmd_doctor(store, args):
    profile = store.profile()
    _, _, report = hosts_for(args, profile)
    closed = closed_lanes(profile)
    plugins = ["askwright", "artwright", "pixelwright", "musicwright", "sfxwright", "cinewright", "voicewright", "everwrite", "editwright", "game-juice", "polywright",
               "ludowright", "marketwright", "comfyui-gen", "unity-agent", "roblox-agent", "tokenwright", "everlast", "evergreen"]
    return {"plugins": {p: bool(find_skill(p)) for p in plugins}, "ask_py": find_ask(profile), "hosts": report,
            "closed_lanes": closed, "open_lanes": sorted(set(profile.get("lanes", {})) - set(closed)),
            "conflicts": profile_conflicts(profile), "dependencies": dependency_problems(store.items()),
            "repo_found": project_repo(store, profile.get("repo", ".")).exists()}


def profile_conflicts(profile):
    """Settings that contradict each other, so a session does not find out mid-batch."""
    out = []
    unknown = [c for c in profile.get("order") or () if c not in ORDER]
    if unknown:
        out.append("order names unknown categories (" + ", ".join(map(str, unknown)) + "): use " + ", ".join(ORDER))
    if "owner-note" in (profile.get("order") or ())[1:]:
        out.append("order lists owner-note after other work: the owner's own request always ranks first, so that place is ignored")
    machines = machine_lanes(profile)
    if profile.get("machines") and not machines:
        out.append('machines is not {"<computer>": {"lanes": [...]}}, so next ignores it')
    if machines:
        me = grw_remote.machine((profile.get("work") or {}).get("remote"))
        if me.lower() not in {name.lower() for name in machines}:
            out.append(f"machines does not name this computer ({me}), so next offers it every lane: add machines.{me}, or set GRINDWRIGHT_MACHINE")
        for name, entry in machines.items():
            raw = profile["machines"][name]
            if not entry and raw not in (None, {}):
                out.append(f'machines.{name} has no "lanes" or "skip_lanes" that is a list, so that computer gets every lane')
            strange = sorted({lane for lanes in entry.values() for lane in lanes} - set(profile.get("lanes") or {}))
            if strange:
                out.append(f"machines.{name} names lanes the profile does not have: " + ", ".join(strange))
    guard = str(profile.get("guards", {}).get("stack_on_pending", "deny"))
    if not guard.startswith("allow"):
        for name, lane in profile.get("lanes", {}).items():
            if lane.get("stack_on_pending") is True:
                out.append(f"lane {name} sets stack_on_pending true but guards.stack_on_pending says '{guard}': "
                           "the guard wins and work goes from main; change one")
    return out


def project_repo(store, repo):
    """A relative repo means relative to the project holding ai-docs/grind, not to wherever the shell is."""
    path = Path(repo)
    state = Path(store.root).resolve()
    if path.is_absolute() or state.parent.name != "ai-docs":
        return path
    return state.parent.parent / path


SKIP_DIRS = {".git", "node_modules", "Library", "Temp", "Logs", "obj", "bin", "Builds", "__pycache__", ".venv", "venv"}
SOURCE_SUFFIXES = (".cs", ".py", ".lua", ".gd", ".ts", ".js")
MARKER = re.compile(r"\b(?:TODO|FIXME|HACK)\b")


def gap_lane(profile):
    """Gap findings need an open lane: `log` and `add` refuse any other."""
    lanes = profile.get("lanes", {})
    if not lanes:
        return "features"
    for name in ("features", "bugs", "gaps"):
        if name in lanes:
            return name
    for kind in ("code", "maintenance"):
        for name, lane in lanes.items():
            if lane.get("kind") == kind:
                return name
    return sorted(lanes)[0]


def scan_repo(repo, limit=5000):
    """One pruned walk: rglob through an engine's cache folders took minutes."""
    markers, sources, sample, marketing = 0, 0, [], []
    for folder, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in dirs + files:
            if "marketing" in name.lower() and len(marketing) < 5:
                marketing.append(str(Path(folder) / name))
        for name in sorted(files):
            if sources >= limit or not name.endswith(SOURCE_SUFFIXES):
                continue
            sources += 1
            path = Path(folder) / name
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for number, line in enumerate(lines, 1):
                if MARKER.search(line):
                    markers += 1
                    if len(sample) < 15:
                        sample.append(f"{path.relative_to(repo).as_posix()}:{number}: {line.strip()[:80]}")
    return {"code_markers": markers, "files_scanned": sources, "sample": sample}, marketing


def cmd_discover(store, args):
    """Read-only signals of unfinished work. The agent reads them and adds items with a real source."""
    grw_work.refuse_new_work(store, "discover")
    profile = store.profile()
    repo = project_repo(store, args.repo or profile.get("repo", "."))
    signals = []
    if not repo.is_dir():
        raise SystemExit(f"repo {repo} not found")
    gaps = gap_lane(profile)
    finished = " ".join(" ".join(str(i.get(k, "")) for k in ("title", "source", "goal", "evidence"))
                        for i in store.items() if i["state"] in ("done", "dropped"))
    road = store.road()
    for stone in road.get("milestones", []):
        tied = [i for i in store.items() if i.get("road") == stone.get("id")]
        open_ = [i for i in tied if i["state"] not in ("done", "dropped")]
        if not open_:
            signals.append({"lane": gaps, "road": stone.get("id"), "title": stone.get("title"), "status": stone.get("status"),
                            "done_items": sum(i["state"] == "done" for i in tied),
                            "note": "no open work on this milestone: survey the game against it (play, read its systems and "
                                    "design docs) and add items for each gap, with --road; mark it met only with evidence"})
    for name, lane in (("juice-report.md", "juice"), ("PROJECT_REVIEW.md", gaps)):
        for path in list(repo.glob(name)) + list(repo.glob(f"ai-docs/{name}")):
            text = path.read_text(encoding="utf-8", errors="replace")
            marks = re.findall(r"^#+ (S-\d+[^\n]*)", text, re.M)
            left = [m for m in marks if not re.search(re.escape(m.split()[0]) + r"\b", finished)]
            if marks and not left:
                continue  # every suggestion is already in the ledger
            signals.append({"lane": lane, "file": str(path), "count": len(left) or None, "sample": left[:3]})
    for rel in ("Docs/Agent Todos.md", "TODO.md", "ai-docs/TODO.md"):
        path = repo / rel
        if path.exists():
            text = path.read_text(encoding="utf-8", errors="replace")
            signals.append({"lane": gaps, "file": str(path), "open_items": len(re.findall(r"^\s*[-*] (?:\[ \] )?", text, re.M))})
    tests = [p for p in ("Tests", "tests", "test") if (repo / p).is_dir()]
    test_lane = next((n for n, l in profile.get("lanes", {}).items() if l.get("kind") == "tests"), "testing")
    signals.append({"lane": test_lane, "test_dirs": tests or None,
                    "note": "run them; none means a gap. Then look for missing kinds: unit, integration, end-to-end, snapshot, "
                            "property, regression for each fixed bug, or a new check this project needs that nobody has named"})
    scan, marketing = scan_repo(repo)
    signals.append(dict(scan, lane=gaps))
    signals.append({"lane": "marketing", "files": marketing, "note": "no plan found" if not marketing else "check its age and stats"})
    stale = stale_tracks(store, repo)
    if stale:
        signals.append({"lane": anim_lane(profile), "stale_animations": len(stale), "sample": [t["animation"] for t in stale[:5]],
                        "note": "start or end image changed since render: `grw.py track check --add`"})
    demo = profile.get("demo") or {}
    if demo.get("enabled"):
        signals.append({"lane": "demo", "scope": demo.get("scope"), "build": demo.get("build"),
                        "note": "keep the demo slice building and current with main: build it, play its path, list what main "
                                "changed inside the slice; publishing is the owner's call (references/demo.md)"})
    if not args.no_gh and shutil.which("gh"):
        for kind, cmd in (("pr", "pr"), ("issue", "issue")):
            try:
                done = subprocess.run(["gh", cmd, "list", "--json", "number,title", "--limit", "30"], cwd=str(repo),
                                      capture_output=True, text=True, encoding="utf-8", timeout=30)
            except subprocess.TimeoutExpired:
                continue
            if done.returncode == 0:
                rows = json.loads(done.stdout or "[]")
                signals.append({"lane": gaps, kind + "s": len(rows), "sample": [r["title"] for r in rows[:5]]})
    if not args.dry_run:
        store.event("discover", signals=len(signals))
    rejected = [{"finding": e.get("finding"), "why": e.get("why")} for e in store.events() if e.get("type") == "rejected"]
    return {"signals": signals, "rejected": rejected, "open_lanes": sorted(profile.get("lanes", {})),
            "rule": "road signals come first: an unmet milestone with no open work is not an empty ledger; skip what is in rejected; add an item only with a real --source; markers miss dead data, so also check that data rows have code behind them; if nothing is worth doing, say so and stop"}


def cmd_metrics(store, args):
    lanes = {}
    for event in store.events():
        lane = event.get("lane")
        if not lane:
            continue
        row = lanes.setdefault(lane, {"claims": 0, "questions": 0, "accepted": 0, "rejected": 0, "redos": 0, "rules": 0, "done": 0})
        kind = event["type"]
        if kind == "claim":
            row["claims"] += 1
        elif kind == "asked":
            row["questions"] += event.get("questions", 0)
        elif kind == "resolved":
            row["accepted"] += event.get("accepted", 0)
            row["rejected"] += event.get("rejected", 0)
            row["rules"] += event.get("rules", 0)
        elif kind == "redo":
            row["redos"] += 1
        elif kind == "done":
            row["done"] += 1
    for row in lanes.values():
        row["questions_per_accepted"] = round(row["questions"] / row["accepted"], 2) if row["accepted"] else None
    sessions = [e for e in store.events() if e["type"] == "session_end"]
    finished = [i for i in store.items() if i["state"] == "done"]
    return {"machine_done": len(finished), "human_unproven": [i["id"] for i in finished if i.get("oracle") != "human"], "lanes": lanes, "sessions": len(sessions), "nothing_made": sum(1 for s in sessions if s.get("nothing_made"))}


def cmd_new_work(store, args):
    """Turn new work off (only owner-driven items rank) or on again, or show it. Stored in mode.json; nothing else moves."""
    path = store.root / grw_work.MODE_FILE
    if args.action != "show":
        row = {"new_work": args.action, "since": stamp(), "session": store.sid}
        if args.why:
            row["why"] = args.why
        write_atomic(path, json.dumps(row, ensure_ascii=False, indent=1) + "\n")
        store.event("new_work", value=args.action, why=args.why)
    mode = grw_work.new_work_mode(store)
    live = [i for i in store.items() if i["state"] in ("ready", "drafted")]
    mode["owner_driven"] = [i["id"] for i in live if grw_work.owner_driven(i)]
    mode["held" if mode["new_work"] == "off" else "new_work_items"] = [i["id"] for i in live if not grw_work.owner_driven(i)]
    return mode


def cmd_session(store, args):
    session = store.session()
    if args.action == "start":
        failures = eval_isolation_failures(store.profile())
        if failures:
            raise Refused(failures)
        session = {"started": stamp(), "budget": args.budget, "used": 0}
        store.save_session(session)
        store.event("session_start", budget=args.budget)
        mine = [i["id"] for i in store.items() if i["state"] == "running" and owner_of(i) == store.sid]
        answer = dict(session, sync=brief_sync(store, cmd_sync(store, args)), next=cmd_next(store, args))
        if mine:
            answer["yours_running"] = mine
        knowledge = store.profile().get("work", {}).get("knowledge")
        if knowledge:
            answer["knowledge"] = knowledge
        return answer
    if args.action in ("pause", "release"):
        items = store.items()
        for item in items:
            if item.get("handling", {}).get("session") == store.sid:
                item.pop("handling")
            if item["state"] == "running" and owner_of(item) == store.sid:
                item["state"] = "ready"
                if store.sid != SOLO:
                    item["paused_by"] = store.sid
                item.setdefault("checkpoints", []).append({"ts": stamp(), "note": f"paused: {args.reason}"})
                item.pop("lease_until", None)
                if args.action == "release":
                    remote_release(store, item)
                touch(item)
        store.save_items(items)
        if args.action == "release":
            store.event("released")
            return {"released": store.sid}
        session.update({"paused": args.reason, "resume_after": args.until})
        store.save_session(session)
        store.event("paused", reason=args.reason, until=args.until)
        return session
    verdict = cut(stop_verdict(store, args))
    started = session.get("started", "")
    untriaged = pr_lessons_due(store.items(), started)
    if untriaged:
        verdict.setdefault("blockers", {})["merged-pr-without-lesson"] = group(untriaged)
    if args.action == "check":
        return verdict
    made = [e for e in store.events() if e.get("ts", "") >= started and e["type"] in ("done", "asked", "detached", "resolved", "redo", "drafted")]
    unsaid = made and not (args.lesson or args.no_lessons)
    if unsaid:
        verdict.setdefault("blockers", {})["lessons-not-said"] = group([])
    if not verdict["may_stop"] and not args.force:
        kinds = ", ".join(f"{kind} ({b['count']})" if b["count"] else kind for kind, b in verdict["blockers"].items())
        raise Refused(verdict["why"] + ["everything that keeps this session open, by kind: " + kinds + "; see blockers"], **verdict)
    if untriaged and not args.force:
        raise Refused([f"merged PRs not yet triaged for lessons: {', '.join(untriaged)}. Per PR: `hw.py own OWNER/REPO "
                       "--pr N` (harvestwright) says already harvested, smooth, or worth a lesson; harvest a lesson "
                       "(leak test: no product specifics in public plugins), then `grw.py pr-lesson <id> --verdict "
                       "smooth|already|lesson|kept-private`: references/loop.md#learn-from-merged-prs"] +
                      (["then say what this session learned: --lesson or --no-lessons"] if unsaid else []), untriaged=untriaged)
    if unsaid:
        raise Refused(["say what this session learned before ending: --lesson '<plugin or project>: <lesson> -> <where it went>' "
                       "(repeatable), or --no-lessons '<why nothing>'. Lessons about a plugin you used (pixelwright, artwright, "
                       "...) go to that plugin's LEARNINGS or a fix: references/loop.md#learn-from-the-work"])
    store.event("session_end", made=len(made), nothing_made=not made, forced=bool(args.force), reason=args.force,
                lessons=args.lesson or [], no_lessons=args.no_lessons)
    return {"ended": True, "made": len(made), "nothing_made": not made,
            "reminder": ("run evergreen-wrapup if installed (skip quietly if not), then update HANDOFF.md and print the "
                         "one-line start command; a project prompt's own end steps add to these, never replace them")}


def survey_window(store):
    """Start of the window a discovery or survey counts in: this session, or the crew's shared hours."""
    if store.sid != SOLO:
        return (now() - dt.timedelta(hours=DISCOVER_HOURS)).isoformat(timespec="seconds")
    return store.session().get("started", "")


def unsurveyed(store):
    """Unmet milestones of a confirmed road with no open work and no survey in this window: work may exist there unseen.
    A milestone whose items are all done or dropped is not finished; it needs a fresh look each window."""
    road = store.road()
    if not road.get("confirmed"):
        return []
    items, since = store.items(), survey_window(store)
    looked = {e.get("road") for e in store.events() if e.get("type") == "survey" and e.get("ts", "") >= since}
    out = []
    for m in road.get("milestones", []):
        mid = m.get("id")
        if m.get("met") or mid in looked:
            continue
        if any(i.get("road") == mid and i["state"] not in ("done", "dropped") for i in items):
            continue
        out.append(mid)
    return out


def cmd_surveyed(store, args):
    """Record a survey of one milestone. Finding nothing needs a reason, so a skipped look cannot pass for one."""
    grw_work.refuse_new_work(store, "surveyed")
    ids = [m.get("id") for m in store.road().get("milestones", [])]
    if args.milestone not in ids:
        raise SystemExit(f"no milestone {args.milestone}; road has: {', '.join(ids)}")
    added = [i["id"] for i in store.items() if i.get("road") == args.milestone and i["state"] not in ("done", "dropped")]
    if not added and not args.why:
        raise SystemExit("no open item names this milestone: add items with --road, or pass --why saying what you checked and why nothing is missing")
    store.event("survey", road=args.milestone, open_items=added, why=args.why)
    return {"surveyed": args.milestone, "open_items": added, "left": unsurveyed(store)}


def group(rows, top=TOP):
    return {"count": len(rows), "items": rows[:top]}


def stop_blockers(store, result, running):
    """Everything between this session and its end, by kind, so one refusal shows it all. The kinds after the ranked
    ones only count once nothing is selectable."""
    kinds = {}
    if running:
        kinds["still-running"] = running
    for r in result["ranked"]:
        kind = r["action"] if r["action"] != "work" else "work" if r["category"] == "other" else r["category"]
        kinds.setdefault(kind, []).append(f"{r['id']}: {r['title'][:80]}")
    if not result["quiet"]:
        blind = unsurveyed(store)
        if blind:
            kinds["milestone-not-surveyed"] = blind
        if not result["discovered"] and store.profile().get("discover", []):
            kinds["no-discovery-pass"] = ["grw.py discover, then " + ", ".join(store.profile()["discover"])]
    return {kind: group(rows) for kind, rows in kinds.items()}


def stop_verdict(store, args):
    """A session may stop on a usage limit, an empty budget, or nothing selectable after a discovery pass."""
    session, items = store.session(), store.items()
    if session.get("paused"):
        return {"may_stop": True, "why": [f"paused: {session['paused']}"]}
    running = [i["id"] for i in items if i["state"] == "running" and owner_of(i) == store.sid and not unfinished_blockers(i, items)]
    result = settled_ranking(store, args, anyway=getattr(args, "action", None) == "end")
    blockers = stop_blockers(store, result, running)
    if running:
        return {"may_stop": False, "blockers": blockers, "why": ["still running: " + ", ".join(running) + ": finish them (done, drafted, hold), hand them to a wait (wait-human, wait-machine), or give them back "
                                   "with session release. Game code rarely needs an open editor: batchmode compile and tests "
                                   "run headless on the worktree (references/engine-verify.md), so try that before calling it blocked. "
                                   "--force is for a real fault, not for open items"]}
    if result["ranked"]:
        top = result["ranked"][0]
        return {"may_stop": False, "blockers": blockers, "why": [f"{top['id']} is selectable: {top['title']}"], "next": top}
    if session.get("budget") and any("budget" in " ".join(d["why"]) for d in result["deferred"]):
        return {"may_stop": True, "why": ["what is left costs more than the budget"], "deferred": result["deferred"]}
    if result["quiet"]:
        return {"may_stop": True, "stopped": "no-new-work", "why": [QUIET_STOP], "deferred": result["deferred"],
                "waiting_on": waiting_report(store)}
    if not result["discovered"] and store.profile().get("discover", []):
        return {"may_stop": False, "blockers": blockers, "why": ["nothing selectable and no discovery pass this session: run discover, then " + ", ".join(store.profile().get("discover", []))]}
    if unsurveyed(store):
        return {"may_stop": False, "blockers": blockers, "why": ["road milestone(s) not surveyed this window: " + ", ".join(unsurveyed(store)) + ": add items with --road, record grw.py surveyed, or mark met"]}
    waits = waiting_report(store)
    why = ["nothing selectable after a discovery pass"]
    if waits:
        why.append(f"nothing can move until {len(waits)} decision(s) come from a person: see WAITING.md and say so plainly")
        if wait_due(store):
            why.append("first wait for their answers: grw.py wait-answers, again until it says answered or spent")
    return {"may_stop": True, "why": why, "deferred": result["deferred"], "waiting_on": waits}


def answer_wait_minutes(profile):
    """How long a session that would stop on human decisions waits for answers first. 0 turns the wait off."""
    try:
        return min(ANSWER_WAIT_MAX, max(0.0, float(profile.get("answer_wait_minutes", ANSWER_WAIT_MINUTES))))
    except (TypeError, ValueError):
        return float(ANSWER_WAIT_MINUTES)


def wait_due(store):
    """An answer wait would run: it is on, some waiting item has an askwright set, and this session's wait is not spent."""
    if not answer_wait_minutes(store.profile()):
        return False
    if not any(i["state"] == "waiting-on-human" and i.get("set") for i in store.items()):
        return False
    wait = store.session().get("answer_wait")
    return not wait or parse_time(wait["until"]) > now()


def start_waiters(ask, sets, seconds):
    """One `ask.py status --wait-done --claim` per set, all at once. Output goes to a file, so a long answer never fills a pipe."""
    waiters = []
    for item_id, set_path in sets:
        out = tempfile.TemporaryFile()
        process = subprocess.Popen([sys.executable, ask, "status", set_path, "--wait-done", "--timeout", str(int(seconds)), "--claim"],
                                   stdout=out, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        waiters.append({"id": item_id, "set": set_path, "process": process, "out": out})
    return waiters


def waiter_result(waiter):
    waiter["out"].seek(0)
    text = waiter["out"].read().decode("utf-8", "replace")
    waiter["out"].close()
    try:
        return json.loads(text)
    except ValueError:
        return {"ok": False, "error": text[:300] or f"ask.py exited {waiter['process'].returncode}"}


def stop_waiters(waiters):
    """Stop the waiters still running, each by its own PID (they are this process's children, never found by name). ask.py
    ignores the waiter file a killed one leaves behind, because that pid is dead."""
    stopped = []
    for waiter in waiters:
        if waiter["process"].poll() is None:
            waiter["process"].kill()
            with contextlib.suppress(subprocess.TimeoutExpired):
                waiter["process"].wait(timeout=10)
            stopped.append({"id": waiter["id"], "set": waiter["set"], "pid": waiter["process"].pid})
        if not waiter["out"].closed:
            waiter["out"].close()
    return stopped


def watch_waiters(waiters, seconds):
    """The first waiter whose set came back done, with its answer; None once every waiter ended or the call's time is up."""
    give_up = time.monotonic() + seconds + 30
    running, errors = list(waiters), []
    while running and time.monotonic() < give_up:
        for waiter in list(running):
            if waiter["process"].poll() is None:
                continue
            running.remove(waiter)
            result = waiter_result(waiter)
            if result.get("done"):
                return waiter, result, errors
            if result.get("ok") is False:
                errors.append({"id": waiter["id"], "set": waiter["set"], "error": str(result.get("error") or result.get("errors"))[:200]})
        time.sleep(0.2)
    return None, None, errors


SPENT = "the answer wait is spent: stop as before, and say nothing can move until those decisions"


def end_wait(store, resumed):
    """Answers this session took: drop the deadline, so a later stall gets the full wait again. Otherwise the session stops,
    so mark the wait spent and session check stops asking for it."""
    session = store.session()
    if resumed:
        session.pop("answer_wait", None)
    else:
        session["answer_wait"] = dict(session.get("answer_wait") or {"started": stamp()}, until=stamp())
    store.save_session(session)


def cmd_wait_answers(store, args):
    """Before stopping on human decisions alone, wait for the askwright sets they name, so the page can say the agent is
    waiting and the person's All done continues this session. One call waits at most ANSWER_CALL_SECONDS (a foreground tool
    call is capped at 10 minutes); the overall deadline starts at the first call and lives in the session file. The state
    lock is held only to read and write state, never during the wait."""
    profile = store.profile()
    minutes = answer_wait_minutes(profile) if args.minutes is None else min(ANSWER_WAIT_MAX, max(0.0, args.minutes))
    with state_lock(store.root):
        verdict = stop_verdict(store, args)
        if not verdict["may_stop"]:
            raise Refused(["work is selectable, so do not wait: " + "; ".join(verdict["why"])])
        sets = [(i["id"], i["set"]) for i in store.items() if i["state"] == "waiting-on-human" and i.get("set")]
        if not minutes:
            return {"waited": False, "minutes_left": 0, "why": "answer_wait_minutes is 0: stop as before"}
        if not verdict.get("waiting_on") or not sets:
            return {"waited": False, "minutes_left": 0, "why": "nothing waits on an askwright set: stop as before"}
        ask = find_ask(profile)
        if not ask:
            raise Refused([ASK_MISSING])
        session = store.session()
        wait = session.get("answer_wait")
        if not wait:
            wait = {"started": stamp(), "until": (now() + dt.timedelta(minutes=minutes)).isoformat(timespec="seconds")}
            session["answer_wait"] = wait
            store.save_session(session)
            store.event("answer_wait", minutes=minutes, sets=[s for _, s in sets])
        left = (parse_time(wait["until"]) - now()).total_seconds()
        if left <= 0:
            return {"waited": False, "minutes_left": 0, "since": wait["started"], "next": SPENT}
        # A set already marked done was handed over before this wait; waiting on it would return at once on every call.
        already = [i for i, s in sets if ask_call(ask, "status", s).get("done")]
        sets = [(i, s) for i, s in sets if i not in already]
        if not sets:
            report = brief_sync(store, cmd_sync(store, args))
            moved = bool(report.get("answers") or report.get("closed_sets"))
            end_wait(store, moved)
            write_board(store)
            return {"waited": False, "already_done": already, "sync": report,
                    "next": "answers were already in: go to step 2 (grw.py next --claim)" if moved else
                    "every waiting set is already marked done, so there is nothing to wait for: stop as before"}
    seconds = max(1, min(ANSWER_CALL_SECONDS, left))
    waiters = start_waiters(ask, sets, seconds)
    try:
        winner, result, errors = watch_waiters(waiters, seconds)
    finally:
        stopped = stop_waiters(waiters)
    answer = {"waited": True, "sets": [s for _, s in sets]}
    if errors:
        answer["errors"] = errors
    if stopped:
        answer["stopped_waiters"] = stopped
    if not winner:
        left = (parse_time(wait["until"]) - now()).total_seconds()
        answer.update({"answered": False, "minutes_left": max(0, round(left / 60, 1)),
                       "next": "no answer yet: run grw.py wait-answers again" if left > 0 else SPENT})
        return answer
    claim = result.get("claim") or {}
    answer.update({"answered": True, "id": winner["id"], "set": winner["set"], "claimed": bool(claim.get("claimed")),
                   "claim": "claimed" if claim.get("claimed") else claim.get("reason") or "none"})
    with state_lock(store.root):
        end_wait(store, answer["claimed"])
        store.event("answer_wait_done", id=winner["id"], set=winner["set"], claimed=answer["claimed"], reason=answer["claim"])
        if answer["claimed"]:
            answer["sync"] = brief_sync(store, cmd_sync(store, args))
            answer["next"] = "answers arrived and this session took them: go to step 2 (grw.py next --claim)"
        else:
            reasons = {"person-continues": "the person unticked Continue with agent and carries on themselves",
                       "already-claimed": "another session or agent took these answers"}
            answer["next"] = reasons.get(claim.get("reason"), "the answers were not handed to this session") + ": stop as before"
        write_board(store)
    return answer


def cmd_plan(store, args):
    """The read-only dry run: road, ranked ledger, deferred work, queue, proposed questions."""
    profile, road, items = store.profile(), store.road(), store.items()
    result = ranking(store, args)
    out = [f"# Plan: {profile.get('project')} ({stamp()[:10]})", ""]
    confirmed = "confirmed" if road.get("confirmed") else "NOT confirmed yet"
    out += [f"## Road to finished ({confirmed})", "", road.get("finished_means") or "(not written)", ""]
    for stone in road.get("milestones", []):
        out.append(f"- **{stone.get('id')}** (weight {stone.get('weight', 1)}): {stone.get('title')}. {stone.get('status', '')}")
    closed = closed_lanes(profile)
    out += ["", "## Lanes closed by a missing plugin", ""]
    out += [f"- {k}: needs {', '.join(v)}" for k, v in closed.items()] or ["- none"]
    out += ["", "## Ranked", "", "| # | score | action | class | lane | item | why |", "|---|---|---|---|---|---|---|"]
    for n, row in enumerate(result["ranked"], 1):
        out.append(f"| {n} | {row['score']} | {row['action']} | {row['class']} | {row['lane']} | {row['title']} ({row['id']}) | {'; '.join(row['why'])} |")
    if result["capped"]:
        out += ["", "## Over their share cap", ""] + [f"- {c['title']} ({c['id']})" for c in result["capped"]]
    if result["deferred"]:
        out += ["", "## Deferred, and why", ""] + [f"- {d['title']} ({d['id']}): {'; '.join(d['why'])}" for d in result["deferred"]]
    waiting = [i for i in items if i["state"].startswith("waiting")]
    if waiting:
        out += ["", "## Waiting", ""] + [f"- {i['title']} ({i['id']}): {i['state']}, {i.get('person', '')} {i.get('waits_for', '')}" for i in waiting]
    queue = cmd_queue(store, args)
    if queue["proposed_questions"]:
        out += ["", "## Proposed questions, most unblocking first", ""]
        out += [f"- {q['person'] or '?'}: {q['question']} Guess: {q['guess']}" for q in queue["proposed_questions"]]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- tracks

def file_hash(path):
    """sha256 of a file, or None when it is gone."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def anim_lane(profile):
    lanes = profile.get("lanes", {})
    return next((n for n, l in lanes.items() if l.get("kind") == "animation"), "animation")


def save_tracks(store, tracks):
    write_atomic(store.root / "tracks.json", json.dumps(tracks, indent=2, sort_keys=True) + "\n")


def stale_tracks(store, repo):
    """Animations whose start or end image changed or vanished since they were rendered."""
    stale = []
    for name, t in sorted(read_json(store.root / "tracks.json", {}).items()):
        changed = []
        for role in ("start", "end"):
            src = t.get(role)
            if not src:
                continue
            now = file_hash(repo / src)
            if now != t.get(role + "_sha"):
                changed.append({"role": role, "image": src, "state": "missing" if now is None else "changed"})
        if changed:
            stale.append({"animation": name, "output": t.get("output"), "changed": changed})
    return stale


def cmd_track(store, args):
    """Track the start and end images each animation was made from; flag animations to redo when one changes."""
    profile = store.profile()
    repo = project_repo(store, args.repo or profile.get("repo", "."))
    tracks = read_json(store.root / "tracks.json", {})
    if args.action in ("record", "forget") and not args.name:
        raise Refused([f"{args.action} needs the animation name"])
    if args.action == "record":
        if not (args.start or args.end):
            raise Refused(["record needs --start, --end or both"])
        row = {"output": args.output, "recorded": stamp()}
        for role, src in (("start", args.start), ("end", args.end)):
            if src:
                sha = file_hash(repo / src)
                if sha is None:
                    raise Refused([f"--{role} {src}: no such file under {repo}"])
                row[role], row[role + "_sha"] = src, sha
        tracks[args.name] = row
        save_tracks(store, tracks)
        store.event("track", animation=args.name)
        return {"recorded": args.name, "track": row}
    if args.action == "forget":
        tracks.pop(args.name, None)
        save_tracks(store, tracks)
        return {"forgot": args.name}
    stale = stale_tracks(store, repo)
    added = []
    if args.add and stale:
        lane = args.lane or anim_lane(profile)
        open_titles = {i["title"] for i in store.items() if i["state"] not in ("done", "dropped")}
        for s in stale:
            title = f"Redo animation {s['animation']}: source image changed"
            if title in open_titles:
                continue
            what = ", ".join(f"{c['role']} {c['image']} {c['state']}" for c in s["changed"])
            ns = argparse.Namespace(title=title, lane=lane, source=f"grw.py track check: {what}", value=args.value,
                                    human_min=0, cost="M", confidence=None, priority=None, goal=None, road=None,
                                    person=None, host=None, blocked_by=None, owner_note=False,
                                    area=[s["output"]] if s.get("output") else None,
                                    not_duplicate="track check", question=None, guess=None)
            added.append(cmd_add(store, ns)["id"])
    return {"tracked": len(tracks), "stale": stale, "added": added,
            "rule": "re-render each stale animation from its current images, then `track record` it again"}


def cmd_approve(store, args):
    """Record the owner's approval of files as sha256 in approved.lock; a changed file needs a new approval."""
    repo = project_repo(store, args.repo or store.profile().get("repo", "."))
    lock = read_json(store.root / "approved.lock", {})
    done = {}
    for src in args.files:
        sha = file_hash(repo / src)
        if sha is None:
            raise Refused([f"{src}: no such file under {repo}"])
        lock[src] = {"sha256": sha, "approved": stamp(), "by": args.by}
        done[src] = sha
    write_atomic(store.root / "approved.lock", json.dumps(lock, indent=2, sort_keys=True) + "\n")
    store.event("approve", files=sorted(done), by=args.by)
    return {"approved": done}


def cmd_approved(store, args):
    """List approved files; --check fails (exit 1) naming files changed, gone or never approved."""
    repo = project_repo(store, args.repo or store.profile().get("repo", "."))
    lock = read_json(store.root / "approved.lock", {})
    changed = []
    for name, row in sorted(lock.items()):
        sha = file_hash(repo / name)
        if sha != row["sha256"]:
            changed.append({"file": name, "state": "gone" if sha is None else "changed"})
    unapproved = [f for f in (args.files or []) if f not in lock]
    result = {"approved": sorted(lock), "changed": changed, "unapproved": unapproved}
    if args.check and (changed or unapproved):
        result["exit"] = 1
        result["rule"] = "changed or unapproved files need the owner's approval again (grw.py approve) before the work counts as done"
    return result


# ---------------------------------------------------------------- parser

def indent_for(store, args):
    """One line unless asked: --pretty or --no-pretty on the command wins, then "pretty": true in the profile."""
    pretty = args.pretty
    if pretty is None:
        try:
            pretty = read_json(store.profile_path, {}).get("pretty") is True
        except (ValueError, AttributeError, OSError):
            pretty = False
    return 1 if pretty else None


def build_parser():
    parser = argparse.ArgumentParser(prog="grw.py", description=__doc__.split("\n")[0])
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--state", default=os.environ.get("GRINDWRIGHT_STATE", "ai-docs/grind"), help="state folder")
    parser.add_argument("--session", default=os.environ.get("GRINDWRIGHT_SESSION", SOLO), help="this session's name when several share the state")
    parser.add_argument("--pretty", action=argparse.BooleanOptionalAction, default=None, help="indent the JSON for a person; the default is one line, which costs an agent fewer tokens, unless the profile sets \"pretty\": true")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, func, help_text=""):
        p = sub.add_parser(name, help=help_text)
        p.set_defaults(func=func)
        return p

    def probing(p):
        p.add_argument("--no-probe", action="store_true", help="do not contact machines")
        p.add_argument("--hosts-json", help=argparse.SUPPRESS)
        return p

    p = add("init", cmd_init, "scaffold a state folder")
    p.add_argument("--project", required=True)
    p.add_argument("--repo", default=".")
    p.add_argument("--force", action="store_true")

    p = add("add", cmd_add, "add a work item; --source says where the need came from")
    p.add_argument("title")
    p.add_argument("--lane", required=True)
    p.add_argument("--source", required=True, help="file, finding or observation that shows the need")
    p.add_argument("--value", type=int, required=True, choices=range(1, 6), help="how far it moves the project to finished and polished")
    p.add_argument("--human-min", type=int, default=0, help="minutes of a person's attention it will take")
    p.add_argument("--cost", choices=list(COST_UNITS), default="M")
    p.add_argument("--confidence", choices=list(CONFIDENCE), help="how sure the value is")
    p.add_argument("--priority", type=int, choices=range(0, 4), help="0 urgent .. 3 low; omitted means normal (2)")
    p.add_argument("--goal")
    p.add_argument("--road")
    p.add_argument("--person")
    p.add_argument("--host", help="machine tag it needs, such as gpu")
    p.add_argument("--blocked-by", action="append")
    p.add_argument("--owner-note", action="store_true", help="the owner asked for this directly; ranks first")
    p.add_argument("--repair-of", type=int, help="open agent PR number this repairs (failing checks); owner-driven while new work is off")
    p.add_argument("--area", action="append", help="path or resource:name it works in")
    p.add_argument("--appetite", type=int, help="sessions this is worth, set before designing it; a failed pass past it reshapes, never extends")
    p.add_argument("--problem", help="the moment the current way breaks, not a feature name")
    p.add_argument("--not-duplicate", help="it resembles an open item, and why it is different")
    p.add_argument("--question")
    p.add_argument("--guess")
    p.add_argument("--signal", help="player evidence that would show it worked")
    p.add_argument("--from", dest="from_ref", help="finding or hypothesis it came from (demo feedback)")

    p = add("set", cmd_set, "change fields: key=value")
    p.add_argument("id")
    p.add_argument("field", nargs="+")

    p = add("show", cmd_show)
    p.add_argument("id")
    p = add("list", cmd_list)
    p.add_argument("--only", choices=STATES)

    p = probing(add("rank", cmd_rank, "rank everything and say why"))
    p.add_argument("--top", type=int, default=TOP, help="how many ranked and deferred items to print (default 10); the totals are always given")
    p.add_argument("--all", action="store_true", help="print the whole ranking")
    p = probing(add("next", cmd_next, "the one thing to do next"))
    p.add_argument("--claim", action="store_true", help="also claim it when the action is work or draft")
    probing(add("plan", cmd_plan, "read-only dry run in markdown"))
    probing(add("doctor", cmd_doctor, "which plugins and machines exist, which lanes that closes"))

    p = add("claim", cmd_claim, "start an item")
    p.add_argument("id")
    p.add_argument("--area", action="append", help="path or resource:name; refused if another session holds it")
    p.add_argument("--branch")
    p.add_argument("--new-route")
    p.add_argument("--take-over", action="store_true", help="claim paused or handed-off work that is not stale or not yours; refused while the owner is live")

    grw_handoff.add_parser(add).set_defaults(func=cmd_handoff)

    p = add("checkpoint", cmd_checkpoint, "save progress on an item")
    p.add_argument("id")
    p.add_argument("note")
    p.add_argument("--hill", choices=["up", "top", "down"], help="up: still figuring out; down: known steps left")

    p = add("analyse", cmd_analyse, "decide a worst-class item: keep, cut or shave")
    p.add_argument("id")
    p.add_argument("--verdict", required=True, choices=["keep", "cut", "shave"])
    p.add_argument("--note", required=True)
    p.add_argument("--shave-title")
    p.add_argument("--shave-value", type=int, default=2)
    p.add_argument("--shave-human-min", type=int, default=0)

    p = add("derived", cmd_derived, "declare a review artifact and what it is built from")
    p.add_argument("id")
    p.add_argument("path")
    p.add_argument("--source", action="append", default=[])

    p = add("look", cmd_look, "record that you looked at a built artifact")
    p.add_argument("id")
    p.add_argument("path")

    p = add("wait-human", cmd_wait_human, "hand to a person; runs the gates")
    p.add_argument("id")
    p.add_argument("--set")
    p.add_argument("--person")
    p.add_argument("--why")
    p.add_argument("--pr")
    p.add_argument("--steps-hold", help="the PR's verification steps were read against this change and still hold: what you checked")
    p.add_argument("--batch", type=int)
    p.add_argument("--tail", action="store_true", help="fewer than the batch minimum are left in the whole lane")

    p = add("wait-machine", cmd_wait_machine, "a detached render is running")
    p.add_argument("id")
    p.add_argument("--done-file", required=True, help="file that appears when the job ends")
    p.add_argument("--why", required=True)

    add("sync", cmd_sync, "pull in answers, finished renders, expired leases")

    p = add("relay", cmd_relay, "record feedback that came by another route")
    p.add_argument("id")
    p.add_argument("--person", required=True)
    p.add_argument("--note", required=True)

    p = add("resolve", cmd_resolve, "record what the answers became")
    p.add_argument("id")
    p.add_argument("--accepted", type=int, default=0)
    p.add_argument("--rejected", type=int, default=0)
    p.add_argument("--rule", action="append")
    p.add_argument("--no-rule", help="why this answer is a one-off")

    p = add("redo", cmd_redo, "a pass failed; escalates after the profile's limit")
    p.add_argument("id")
    p.add_argument("note")

    p = add("done", cmd_done, "finish an item; evidence is required")
    p.add_argument("id")
    p.add_argument("--evidence", required=True)
    p.add_argument("--oracle", choices=ORACLES, required=True, help="the strongest check it passed")
    p.add_argument("--steps-hold", help="the PR's verification steps were read against this change and still hold: what you checked")
    p.add_argument("--provenance", help="tool, model, seed or source of a generated asset")
    p.add_argument("--shots", action="append", help="screenshots of a visible change, comma-separated or repeated (repo-relative paths or URLs)")
    p.add_argument("--no-shots", help="why a visible change has no screenshot")
    p.add_argument("--allow-stale", help="keep shots that are missing or older than the item's start, and say why")

    p = add("hold", cmd_hold, "a draft is made but the person's review queue is full")
    p.add_argument("id")
    p.add_argument("--person", help="who reviews it; defaults to the item's person, required when it has none")
    p.add_argument("--evidence", required=True)
    p.add_argument("--provenance")
    p.add_argument("--shots", action="append", help="screenshots of a visible change, comma-separated or repeated (repo-relative paths or URLs)")
    p.add_argument("--no-shots", help="why a visible change has no screenshot")
    p.add_argument("--allow-stale", help="keep shots that are missing or older than the item's start, and say why")

    p = add("log", cmd_log, "record finished work in one call")
    p.add_argument("title")
    p.add_argument("--lane", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--value", type=int, default=3)
    p.add_argument("--road")
    p.add_argument("--evidence", required=True)
    p.add_argument("--oracle", choices=ORACLES, required=True)
    p.add_argument("--provenance")
    p.add_argument("--shots", action="append", help="screenshots of a visible change, comma-separated or repeated")
    p.add_argument("--no-shots", help="why a visible change has no screenshot")
    p.add_argument("--allow-stale", help="keep shots that are missing or older than the item's start, and say why")

    p = add("reject", cmd_reject, "a finding was looked at and is not worth an item")
    p.add_argument("finding")
    p.add_argument("--source")
    p.add_argument("--why", required=True)

    p = add("pr-lesson", cmd_pr_lesson, "triage a merged PR for lessons; no id lists the ones due")
    p.add_argument("id", nargs="?")
    p.add_argument("--verdict")
    p.add_argument("--note", help="where the lesson went")

    p = add("drop", cmd_drop)
    p.add_argument("id")
    p.add_argument("--why", required=True)

    add("board", cmd_board, "who works where, notes, decisions waited on")
    p = add("note", cmd_note, "tell the other sessions something")
    p.add_argument("text")
    p.add_argument("--area")
    grw_work.add_parsers(add)
    grw_status.add_parsers(add)
    grw_product.add_parsers(add)

    add("queue", cmd_queue, "what each person has open, and proposed questions")

    p = add("guard", cmd_guard, "may I? merge, touch_main, stack_on_pending, touch, post, publish, deploy...")
    p.add_argument("action")
    p.add_argument("target", nargs="?")

    p = add("pr-brief", cmd_pr_brief, "breakdown of a branch's changes and how much its risk asks the PR to explain")
    p.add_argument("--base", default="origin/HEAD")
    p.add_argument("--head", default="HEAD")
    p.add_argument("--repo")
    p.add_argument("--markdown", action="store_true", help="also return a PR body skeleton with the breakdown filled in")

    p = add("lint-text", cmd_lint_text, "check PR or commit text against the project's text bans")
    p.add_argument("file", nargs="?")

    p = add("track", cmd_track, "record an animation's start/end images; check which animations are stale")
    p.add_argument("action", choices=["record", "check", "forget"])
    p.add_argument("name", nargs="?", help="animation name (record, forget)")
    p.add_argument("--start", help="start image, relative to the repo")
    p.add_argument("--end", help="end image, relative to the repo")
    p.add_argument("--output", help="the rendered animation file")
    p.add_argument("--repo")
    p.add_argument("--add", action="store_true", help="check: add a redo item per stale animation")
    p.add_argument("--lane", help="lane for redo items (default: the animation-kind lane)")
    p.add_argument("--value", type=int, default=3, choices=range(1, 6))

    p = add("approve", cmd_approve, "record the owner's approval of files (sha256 into approved.lock)")
    p.add_argument("files", nargs="+", help="paths relative to the repo")
    p.add_argument("--by", default="owner", help="who approved")
    p.add_argument("--repo")

    p = add("approved", cmd_approved, "list approved files; --check exits 1 on changed or unapproved files")
    p.add_argument("files", nargs="*", help="files that must be approved (check)")
    p.add_argument("--check", action="store_true")
    p.add_argument("--repo")

    p = add("new-work", cmd_new_work, "off: only answer what owners raised; on: normal selection; show")
    p.add_argument("action", choices=("off", "on", "show"))
    p.add_argument("--why", help="why it was switched, kept in mode.json")
    p = add("discover", cmd_discover, "read-only signals of unfinished work")
    p.add_argument("--repo")
    p.add_argument("--no-gh", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="do not record the pass")

    p = probing(add("wait-answers", cmd_wait_answers, "before stopping on human decisions alone, wait for their askwright answers"))
    p.add_argument("--minutes", type=float, help="overall wait for this session; default the profile's answer_wait_minutes (120; at most 1440, 24 hours), 0 off")

    p = add("surveyed", cmd_surveyed, "record that a road milestone was surveyed this window")
    p.add_argument("milestone")
    p.add_argument("--why", help="required when no open item names the milestone: what you checked")

    add("metrics", cmd_metrics, "questions per accepted item, redos, empty sessions")

    p = probing(add("session", cmd_session, "start, check (may I stop?), pause, end"))
    p.add_argument("action", choices=["start", "check", "pause", "end", "release"])
    p.add_argument("--budget", type=int, help="work units for this session: S=1, M=3, L=8")
    p.add_argument("--reason", default="usage limit")
    p.add_argument("--until")
    p.add_argument("--force", help="end anyway; say why")
    p.add_argument("--lesson", action="append", help="end: '<plugin or project>: <lesson> -> <where it was saved>'")
    p.add_argument("--no-lessons", help="end: why this session taught nothing worth keeping")
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    store = Store(args.state, args.session)
    if args.command != "init":
        store.require()
    # wait-answers takes the state lock itself, and only around reads and writes: a wait must never hold it.
    read_only = args.command in ("wait-answers", "show", "rank", "next", "plan", "doctor", "list", "queue", "guard", "lint-text", "metrics", "status", "init", "approved") and not getattr(args, "claim", False)
    try:
        if read_only:
            result = args.func(store, args)
        else:
            with state_lock(store.root):
                result = args.func(store, args)
                if args.command != "init":
                    settle_claims(store)
                    write_board(store)
    except Refused as refusal:
        print(json.dumps(dict({"ok": False, "refused": refusal.reasons}, **refusal.extra), ensure_ascii=False, indent=indent_for(store, args)))
        return 2
    if isinstance(result, str):
        sys.stdout.write(result)
    else:
        code = result.pop("exit", 0)
        print(json.dumps(dict({"ok": code == 0}, **result), ensure_ascii=False, indent=indent_for(store, args)))
        return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
