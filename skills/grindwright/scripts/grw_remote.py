"""Claims shared through the repository host, so grind runs on different computers do not take the same item.

A local state folder only coordinates sessions on one machine. With "work.remote" in profile.json, every claim also
creates the ref `refs/grindwright/claims/<key>` on the host. Creating a ref that already exists fails (HTTP 422), so the
first machine wins; renewing or taking over is a fast-forward update, which fails if another machine moved it first. The
ref points at an empty commit whose message carries who holds it and until when. It is not a branch, so the host never
lists it with branches or offers a pull request for it. A claim lasts only while the work runs: the open PR is what
keeps other machines off an issue during review (pr_holding), and every sync deletes claims that expired.

Claims made by earlier versions are branches `grind-claim/<key>`. They are still read and honoured, moved to the new place
when claimed again, and deleted like any other claim. Nothing here touches work branches.
"""
import datetime as dt
import json
import os
import socket

import grw_work
from grw_work import Refused

NAMESPACE = "grindwright/claims/"
LEGACY = "heads/grind-claim/"
PREFIX = "refs/" + NAMESPACE
LABEL = "agent-working"
HEAD = "grindwright claim"
SWEEP_GRACE_HOURS = 1


def config(store):
    """The remote block with its repo filled in, or None when the project has one machine."""
    work = store.profile().get("work", {})
    block = work.get("remote")
    if not block:
        return None
    block = dict(block)
    block.setdefault("repo", (work.get("issues") or {}).get("repo"))
    if not block["repo"]:
        raise Refused(['"work.remote" needs a "repo" (or a "work.issues.repo")'])
    return block


def machine(block=None):
    return os.environ.get("GRINDWRIGHT_MACHINE") or (block or {}).get("machine") or socket.gethostname()


def key_for(item):
    if item.get("issue"):
        return f"issue-{item['issue']}"
    pr = item.get("review_of") or item.get("conflict_of")
    if pr:
        return f"pr-{pr}"
    if item.get("accept_test_of"):
        return f"accept-{item['accept_test_of']}"
    return "t-" + grw_work.key_of(item.get("title", item["id"]))


def _api(method, path, body=None):
    argv = ["api", "-X", method, path]
    if body is not None:
        argv += ["--input", "-"]
    out = grw_work.gh(*argv, stdin=json.dumps(body) if body is not None else None)
    return json.loads(out) if out.strip() else {}


def _missing(failed):
    return any("404" in r or "Not Found" in r for r in failed.reasons)


def _lost_race(failed):
    return any("422" in r or "409" in r or "already exists" in r.lower() or "fast forward" in r.lower() for r in failed.reasons)


def _path(key, legacy=False):
    return (LEGACY if legacy else NAMESPACE) + key


def _read_at(repo, path, key):
    try:
        ref = _api("GET", f"repos/{repo}/git/ref/{path}")
    except Refused as failed:
        if _missing(failed):
            return None
        raise
    sha = ref["object"]["sha"]
    commit = _api("GET", f"repos/{repo}/git/commits/{sha}")
    info = parse(commit.get("message", ""))
    info.update(sha=sha, tree=commit["tree"]["sha"], key=key, path=path)
    return info


def read(repo, key):
    """Who holds this key: {sha, machine, session, until, path, ...} or None. The new place first, then the legacy branch."""
    return _read_at(repo, _path(key), key) or _read_at(repo, _path(key, legacy=True), key)


def _delete(repo, path):
    try:
        _api("DELETE", f"repos/{repo}/git/refs/{path}")
    except Refused as failed:
        if not _missing(failed):
            raise


def parse(message):
    for line in reversed(message.strip().splitlines()):
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                break
    return {}


def _base(repo):
    default = _api("GET", f"repos/{repo}")["default_branch"]
    commit = _api("GET", f"repos/{repo}/commits/{default}")
    return commit["sha"], commit["commit"]["tree"]["sha"]


def _commit(repo, key, tree, parent, holder):
    message = f"{HEAD} {key}\n\nAn agent's claim on shared work; deleted when the work ends. Do not merge.\n\n{json.dumps(holder, sort_keys=True)}\n"
    return _api("POST", f"repos/{repo}/git/commits", {"message": message, "tree": tree, "parents": [parent]})["sha"]


def mine(info, me, sid):
    return info.get("machine") == me and info.get("session") == sid


def fresh(info, now_iso):
    return info.get("until", "") > now_iso


def claim(block, item, sid, now_iso, until_iso, take_over=False):
    """Returns {"ok": True, ...} or {"ok": False, "held_by": {...}}. Ref creation is the lock."""
    repo, me, key = block["repo"], machine(block), key_for(item)
    holder = {"machine": me, "session": sid, "item": item["id"], "title": item.get("title", "")[:120],
              "issue": item.get("issue"), "at": now_iso, "until": until_iso}
    info = read(repo, key)
    if info and not mine(info, me, sid) and fresh(info, now_iso):  # a live holder is never taken over, flag or not
        return {"ok": False, "key": key, "held_by": public(info)}
    try:
        if info and info["path"] == _path(key):  # renew, or take over an expired or released claim: a fast-forward only lands if nobody moved it first
            sha = _commit(repo, key, info["tree"], info["sha"], holder)
            _api("PATCH", f"repos/{repo}/git/refs/{info['path']}", {"sha": sha, "force": False})
        else:  # new, or a legacy branch claim moving to the new place: creating the ref is still the lock
            parent, tree = _base(repo)
            sha = _commit(repo, key, tree, parent, holder)
            _api("POST", f"repos/{repo}/git/refs", {"ref": "refs/" + _path(key), "sha": sha})
            if info:
                _delete(repo, info["path"])
    except Refused as failed:
        if not _lost_race(failed):
            raise
        return {"ok": False, "key": key, "held_by": public(read(repo, key) or {}), "race": True}
    return {"ok": True, "key": key, "ref": PREFIX + key, "machine": me, "until": until_iso, "took_over": public(info) if info and not mine(info, me, sid) else None}


def release(block, item, sid):
    """Delete the ref when this machine and session hold it. Someone else's claim is never touched."""
    repo, key = block["repo"], key_for(item)
    info = read(repo, key)
    if not info or not mine(info, machine(block), sid):
        return False
    _delete(repo, info["path"])
    return True


def pr_holding(store, block, item):
    """The open PR that already carries this issue's work, when it is not the item's own. While a PR waits for review
    this is what keeps every machine off the issue, so the claim itself can end when the work leaves running."""
    if not item.get("issue") or item.get("pr"):
        return None
    repo = block["repo"]
    if item.get("issue_repo") and item["issue_repo"] != repo:
        return None
    for pr in grw_work.open_pulls(store, repo):
        if grw_work.claims_issue(pr, item["issue"]):
            return {"pr": pr["number"], "url": pr.get("html_url"), "title": (pr.get("title") or "")[:120]}
    return None


def hand_back(block, item, by, to, now_iso):
    """A handoff from outside the holding session: end the claim's lease now with a fast-forward update, never a
    delete, so the holder's record stays and the addressee's claim (a take-over of an expired claim) can land."""
    repo, key = block["repo"], key_for(item)
    info = read(repo, key)
    if not info:
        return False
    holder = {k: v for k, v in info.items() if k not in ("sha", "tree", "key")}
    holder.update(until=now_iso, handed_to=to, handed_by=by, handed_at=now_iso)
    sha = _commit(repo, key, info["tree"], info["sha"], holder)
    _api("PATCH", f"repos/{repo}/git/refs/{info['path']}", {"sha": sha, "force": False})
    return True


def _matching(repo, prefix):
    try:
        refs = _api("GET", f"repos/{repo}/git/matching-refs/{prefix}")
    except Refused as failed:
        if _missing(failed):
            return []
        raise
    return refs if isinstance(refs, list) else []


def claims(block):
    """Every claim on the host, legacy branches first, so a key held in both places reads as the new one."""
    repo, out = block["repo"], []
    for prefix in (LEGACY, NAMESPACE):
        for ref in _matching(repo, prefix):
            key = ref["ref"].split(prefix, 1)[-1]
            commit = _api("GET", f"repos/{repo}/git/commits/{ref['object']['sha']}")
            out.append(dict(parse(commit.get("message", "")), key=key, sha=ref["object"]["sha"], path=prefix + key))
    return out


def sweep_cutoff(now_iso):
    return (dt.datetime.fromisoformat(now_iso) - dt.timedelta(hours=SWEEP_GRACE_HOURS)).isoformat(timespec="seconds")


def sweep(block, listed, now_iso, skip=()):
    """Delete claims whose lease ran out more than SWEEP_GRACE_HOURS ago, whichever machine made them. Such a claim
    protects nothing: any machine may take it over, and the handoff note lives on the item and the issue, not here."""
    cutoff, swept = sweep_cutoff(now_iso), []
    for c in listed:
        if c["path"] in skip or c.get("until", "") >= cutoff:
            continue
        _delete(block["repo"], c["path"])
        swept.append(public(c) | {"key": c["key"]})
    return swept


def public(info):
    return {k: info.get(k) for k in ("machine", "session", "item", "title", "issue", "until", "at") if info.get(k) is not None}


def sync(block, items, sid, now_iso):
    """Mark items another machine holds; give back refs this machine holds for items no longer running; sweep claims
    whose lease ran out, whoever made them."""
    me = machine(block)
    listed = claims(block)
    held = {c["key"]: c for c in listed}
    report = {"machine": me, "others": [], "expired": [], "released": []}
    gone = set()
    for item in items:
        info = held.get(key_for(item))
        if info and not (info.get("machine") == me) and fresh(info, now_iso):
            item["held_remote"] = public(info)
            report["others"].append(dict(public(info), id=item["id"]))
            continue
        item.pop("held_remote", None)
        if info and info.get("machine") != me:
            report["expired"].append(dict(public(info), id=item["id"]))
        if info and info.get("machine") == me and item["state"] != "running":
            if release(block, item, info.get("session")):
                report["released"].append(item["id"])
                gone.add(info["path"])
    report["swept"] = sweep(block, listed, now_iso, skip=gone)
    known = {key_for(i) for i in items}
    report["unknown_here"] = [public(c) | {"key": k} for k, c in held.items() if k not in known and c.get("machine") != me and fresh(c, now_iso)]
    return report


def announce(store, block, item, until_iso):
    """Once per claim on an issue: a label and a marked comment, so people and the other machine's sync see it."""
    if not item.get("issue") or item.get("remote_announced") == machine(block):
        return
    label = block.get("label", LABEL)
    try:
        grw_work.gh("issue", "edit", str(item["issue"]), "-R", block["repo"], "--add-label", label)
    except Refused:
        pass  # a missing label must not stop the work; the ref is the real claim
    grw_work.post_issue_comment(store, block["repo"], item["issue"],
                                f"Working on this from machine `{machine(block)}` (claim `{PREFIX}{key_for(item)}`, held until {until_iso} and renewed while work goes on; given back when the work goes to review). "
                                "Other agents leave it alone until the claim is released or expires.")
    item["remote_announced"] = machine(block)


def unannounce(block, item):
    if not item.get("issue") or not item.pop("remote_announced", None):
        return
    try:
        grw_work.gh("issue", "edit", str(item["issue"]), "-R", block["repo"], "--remove-label", block.get("label", LABEL))
    except Refused:
        pass
