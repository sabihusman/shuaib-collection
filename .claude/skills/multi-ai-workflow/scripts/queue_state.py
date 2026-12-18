#!/usr/bin/env python3
"""Queue state for the captain. READ-ONLY: it posts, merges and edits nothing.

  python <skill>/scripts/queue_state.py
Prints a draft queue issue body, notes for the captain (merge now, order, shared files,
stuck, hung checks, stale AIs, capacity, roll call due or not) and a draft owner status.
The captain checks the draft and posts it. Needs the GitHub CLI (`gh`), signed in.
  --save FILE   also save the raw data it read      --from FILE   use saved data, no network
  --now ISO     pretend it is this time (for tests)
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wf_common import areas_for, die, load_config, match_any, parse_areas, repo_root  # noqa: E402

RED = {"FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE", "ERROR"}
RUNNING = {"QUEUED", "IN_PROGRESS", "WAITING", "PENDING", "REQUESTED", "EXPECTED"}
ROLLCALL = re.compile(r"\s*(captain\s+)?roll call\b", re.I)
PR_FIELDS = "number,title,headRefName,isDraft,createdAt,updatedAt,mergeable,additions,deletions,labels,statusCheckRollup"


def gh(args, root):
    p = subprocess.run(["gh"] + args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        die("gh %s failed: %s" % (" ".join(args[:3]), p.stderr.decode("utf-8", "replace").strip()[-400:]))
    return json.loads(p.stdout.decode("utf-8") or "null")


def gather(cfg, root, now):
    q = cfg["queue"]
    data = {"prs": gh(["pr", "list", "--state", "open", "--limit", "50", "--json", PR_FIELDS + ",files"], root)}
    for pr in data["prs"]:
        pr["files"] = [f["path"] for f in pr.get("files") or []]
    data["issues"] = gh(["issue", "list", "--state", "open", "--limit", "100",
                         "--json", "number,title,labels,createdAt,updatedAt,body"], root)
    for i in data["issues"]:
        i["body"] = (i.get("body") or "")[:4000]
    since = (now - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    data["merged"] = gh(["pr", "list", "--state", "merged", "--limit", "50",
                         "--search", "merged:>=" + since[:10], "--json", "number,title,mergedAt"], root)
    data["body"], data["comments"] = "", []
    if q["issue"]:
        data["body"] = gh(["issue", "view", str(q["issue"]), "--json", "body"], root)["body"]
        since = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        pages = gh(["api", "--paginate", "--slurp",
                    "repos/{owner}/{repo}/issues/%s/comments?per_page=100&since=%s" % (q["issue"], since)], root)
        data["comments"] = [{"at": c["created_at"], "body": (c.get("body") or "")[:600]}
                            for page in pages for c in page]
    data["owner_comments"] = []
    osi = q.get("owner_status_issue")
    if osi and osi != q["issue"]:
        since = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        pages = gh(["api", "--paginate", "--slurp",
                    "repos/{owner}/{repo}/issues/%s/comments?per_page=100&since=%s" % (osi, since)], root)
        data["owner_comments"] = [{"at": c["created_at"], "body": (c.get("body") or "")[:200]}
                                  for page in pages for c in page]
    return data


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def age(then, now):
    if not then:
        return "?"
    m = int((now - then).total_seconds() // 60)
    return "%dm" % m if m < 120 else "%dh" % (m // 60) if m < 48 * 60 else "%dd" % (m // 1440)


def local(dt):
    return dt.astimezone().strftime("%Y-%m-%d %H:%M")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def ai_names(cfg):
    out = []
    for a in cfg["queue"]["ais"]:
        if isinstance(a, dict):
            out.append((a["name"], [norm(p) for p in a.get("branch_prefixes", [])] + [norm(a["name"])]))
        else:
            out.append((a, [norm(a)]))
    return out


def ai_for_branch(branch, ais):
    b = norm(branch)
    for name, prefixes in ais:
        if any(p and b.startswith(p) for p in prefixes):
            return name
    return "?"


def checks(pr, now, budget_min):
    red, running, hung, n = [], 0, [], 0
    for c in pr.get("statusCheckRollup") or []:
        n += 1
        name = c.get("name") or c.get("context") or "check"
        state = (c.get("conclusion") or c.get("state") or "").upper()
        status = (c.get("status") or "").upper()
        if state in RED:
            red.append(name)
        elif status in RUNNING or state in RUNNING:
            running += 1
            start = ts(c.get("startedAt") or c.get("createdAt"))
            if start and now - start > timedelta(minutes=2 * budget_min):
                hung.append("%s %s" % (name, age(start, now)))
    if (pr.get("mergeable") or "").upper() == "CONFLICTING":
        return "conflicted, tests not run", red, hung
    if red:
        return "red: " + ", ".join(red), red, hung
    if running:
        return "running (%d)" % running, red, hung
    if n == 0:
        return "no checks", red, hung
    return "green" if (pr.get("mergeable") or "").upper() == "MERGEABLE" else "green, mergeable unknown", red, hung


def body_lines(body, label):
    return [l.strip() for l in (body or "").splitlines() if l.strip().lower().startswith(label.lower())]


def build(cfg, root, data, now):
    q = cfg["queue"]
    areas = parse_areas(os.path.join(root, cfg["areas_file"]))
    ais = ai_names(cfg)
    labels = lambda x: {l["name"].lower() for l in x.get("labels") or []}
    main_fix = {l.lower() for l in q["main_fix_labels"]}

    prs = []
    for pr in data["prs"]:
        status, red, hung = checks(pr, now, q["gate_budget_min"])
        files = pr.get("files") or []
        _, _, hot = areas_for(files, areas)
        prs.append(dict(pr, status=status, red=red, hung=hung, hot=hot, ai=ai_for_branch(pr["headRefName"], ais),
                        size=(pr.get("additions") or 0) + (pr.get("deletions") or 0),
                        docs_only=bool(files) and all(match_any(f, cfg["docs_globs"]) for f in files) and not hot,
                        main_fix=bool(labels(pr) & main_fix)))
    shared = []
    for i, a in enumerate(prs):
        for b in prs[i + 1:]:
            common = sorted(set(a.get("files") or []) & set(b.get("files") or []))
            if common:
                shared.append((a, b, common))
    conflicts = {p["number"]: sum(1 for a, b, _ in shared if p in (a, b)) for p in prs}

    rank = lambda p: 0 if p["status"] == "green" else 1 if p["status"].startswith(("green", "running", "no checks")) else 2
    queued = [p for p in prs if not p["isDraft"] and not p["docs_only"]]
    queued.sort(key=lambda p: (not p["main_fix"], rank(p), p["size"] > q["size_lines"], conflicts[p["number"]], p["createdAt"]))
    outside = [p for p in prs if not p["isDraft"] and p["docs_only"]]
    drafts = [p for p in prs if p["isDraft"]]

    # heartbeats and capacity from comments that start with an AI name
    beats, caps, last_rollcall, newest = {}, {}, None, None
    for c in sorted(data["comments"], key=lambda c: c["at"]):
        at, text = ts(c["at"]), c["body"]
        first = text.strip().splitlines()[0] if text.strip() else ""
        is_rollcall = bool(ROLLCALL.match(first) or (":" in first and ROLLCALL.match(first.split(":", 1)[1])))
        newest = (at, is_rollcall)
        if is_rollcall:
            last_rollcall = at
        who = next((n for n, _ in ais if norm(first.split(":")[0]) == norm(n)), None) if ":" in first else None
        if not who:
            continue
        beats[who] = at
        m = re.search(r"\bcap\s+(\d{1,3})\s*%(?:[^\n]*?\bresets?\s+([^\n,;|)]+))?", text, re.I)
        if m:
            caps[who] = (int(m.group(1)), (m.group(2) or "").strip() or "?", at)
        elif re.search(r"\bcap\s+unknown\b", text, re.I):
            caps[who] = (None, "?", at)

    out = ["Queue state, checked %s. Read-only: nothing was posted or changed." % local(now), "",
           "Draft queue body:", "```",
           "Queue: open    Checked: %s%s" % (local(now), "    Previous: #" + re.search(r"Previous:\s*#(\d+)", data["body"] or "").group(1)
                                              if re.search(r"Previous:\s*#(\d+)", data["body"] or "") else ""),
           "Order: " + ("  ".join("%d. #%d (%s) %s" % (i + 1, p["number"], p["ai"], p["status"])
                                  for i, p in enumerate(queued)) or "empty")]
    if outside:
        out.append("Outside order (docs/test only): " + ", ".join("#%d %s" % (p["number"], p["status"]) for p in outside))
    if drafts:
        out.append("Drafts: " + ", ".join("#%d (%s)" % (p["number"], p["ai"]) for p in drafts))
    for p in queued:
        if p["red"]:
            out.append("Red: #%d -> fixer %s (author)" % (p["number"], p["ai"]))
    for label in ("Next slot:", "Review:", "Parked:", "Ready, not opened:", "Locks:", "Released:", "Paused:",
                  "Pending owner paste:", "Carried over:"):
        out += body_lines(data["body"], label)
    cap_parts = []
    for name, _ in ais:
        if name in caps and now - caps[name][2] <= timedelta(hours=24) and caps[name][0] is not None:
            pct, reset, at = caps[name]
            flag = " AT CUT-OFF, no new work" if pct >= q["cutoff"] else " small work only" if pct >= q["taper"] else ""
            cap_parts.append("%s %d%%, resets %s (reported %s ago)%s" % (name, pct, reset, age(at, now), flag))
        else:
            cap_parts.append("%s unknown" % name)
    if cap_parts:
        out.append("Capacity: " + "; ".join(cap_parts))
    out.append("```")

    notes = []
    counted = len(queued)
    notes.append("Open PRs counting to the cap: %d of %d%s" % (counted, q["cap"], " (OVER CAP: open no new PRs)" if counted > q["cap"] else ""))
    open_branches = {norm(p["headRefName"]) for p in prs}
    slot_entries = [s.strip() for l in body_lines(data["body"], "Next slot:")
                    for s in l.split(":", 1)[1].split(";") if s.strip() and s.strip().lower() != "none"]
    for s in slot_entries:
        if norm(s.split("(")[0]) in open_branches:
            notes.append("Next slot entry now has an open PR, clear it from the body: " + s)
    waiting = [s for s in slot_entries if norm(s.split("(")[0]) not in open_branches]
    ready = [s.strip() for l in body_lines(data["body"], "Ready, not opened:")
             for s in l.split(":", 1)[1].split(",") if s.strip() and s.strip().lower() != "none"]
    free = q["cap"] - counted - len(waiting)
    if free > 0 and ready:
        pick = [r for r in ready if r not in waiting][:free]
        if pick:
            notes.append("Free code slots: %d. Suggested body line first, then quote it in a comment: Next slot: %s" % (free, "; ".join(pick)))
    slot_h = q.get("slot_hours", 2)
    expired = []
    for s in waiting:
        b = norm(s.split("(")[0])
        named = [ts(c["at"]) for c in data["comments"] if "next slot" in c["body"].lower() and b and b in norm(c["body"])]
        if named and now - max(named) > timedelta(hours=slot_h):
            expired.append(s)
            notes.append("Slot not opened within %dh, passes to the next ready branch: %s (named %s ago)" % (slot_h, s, age(max(named), now)))
    cap_name = q.get("captain")
    eligible = [r for r in ready if r not in expired]
    if cap_name and q["cap"] - counted > 0 and eligible:
        last_c = beats.get(cap_name)
        if not last_c or now - last_c > timedelta(hours=slot_h):
            notes.append("Captain silent %s with a free code slot: by the %dh rule %s may open its PR itself."
                         % ((age(last_c, now) if last_c else "7d+"), slot_h, eligible[0]))
    ready = [p for p in queued + outside if p["status"] == "green"]
    if ready:
        notes.append("Merge now if its review is done or due after merge: " + ", ".join("#%d" % p["number"] for p in ready))
    body_order = [int(n) for l in body_lines(data["body"], "Order:") for n in re.findall(r"#(\d+)", l)]
    open_nums = [p["number"] for p in queued]
    if body_order and [n for n in body_order if n in open_nums] != open_nums:
        notes.append("Order differs from the current body: body %s, suggested %s"
                     % (" ".join("#%d" % n for n in body_order), " ".join("#%d" % n for n in open_nums)))
    for a, b, common in shared[:10]:
        hot = [f for f in common if f in a["hot"]]
        notes.append("Shared files #%d and #%d: %s%s" % (a["number"], b["number"], ", ".join(common[:4]),
                                                          " (hot: %s)" % ", ".join(hot) if hot else ""))
    if queued:
        front = queued[0]
        if front["status"] != "green" and now - ts(front["updatedAt"]) > timedelta(hours=q["stuck_hours"]):
            notes.append("Stuck: #%d at the front is %s, no change for %s. Work the stuck ladder."
                         % (front["number"], front["status"], age(ts(front["updatedAt"]), now)))
    for p in prs:
        if p["hung"]:
            notes.append("Hung checks on #%d: %s. Cancel and rerun once." % (p["number"], "; ".join(p["hung"])))
    released = {norm(n) for l in body_lines(data["body"], "Released:") for n in l.split(":", 1)[1].split("(")[0].split(",")}
    paused = {norm(seg.split(" until")[0]) for l in body_lines(data["body"], "Paused:")
              for seg in l.split(":", 1)[1].split(";") if seg.strip()}
    for name, _ in ais:
        at = beats.get(name)
        if norm(name) in released or norm(name) in paused:
            continue
        if not at or now - at > timedelta(hours=q["stale_hours"]):
            notes.append("Stale: %s (last named comment %s)" % (name, age(at, now) + " ago" if at else "none in 7 days"))
    unattributed = [p["number"] for p in prs if p["ai"] == "?"]
    if unattributed:
        notes.append("Branch names that match no AI: " + ", ".join("#%d" % n for n in unattributed))
    skip = {q["issue"]} | set(q["standing_issues"])
    work = [i for i in data["issues"] if i["number"] not in skip and i.get("labels")]
    need = [("goal", r"\bgoal\b"), ("limits", r"\blimits?\b"), ("owned files", r"owned files"),
            ("acceptance", r"acceptance"), ("done test", r"done (means|test)"), ("size", r"\bsize\b"),
            ("evidence", r"\bevidence\b")]
    local_path = re.compile(r"([A-Za-z]:\\|/Users/|/home/|file://|localhost|127\.0\.0\.1)")
    for i in data["issues"]:
        if i["number"] in skip or "body" not in i:
            continue
        body = i.get("body") or ""
        missing = [n for n, rx in need if not re.search(rx, body, re.I)]
        if not i.get("labels"):
            missing.insert(0, "labels")
        if local_path.search(body):
            missing.append("link C can't open (local path)")
        if missing:
            notes.append("Thin issue #%d, return to author (label not-ready), missing: %s" % (i["number"], ", ".join(missing)))
    owner_labels = q["needs_owner_label"] if isinstance(q["needs_owner_label"], list) else [q["needs_owner_label"]]
    owner = [i for i in data["issues"] if labels(i) & {l.lower() for l in owner_labels}]
    last_status = None
    for c in data["comments"] + data.get("owner_comments", []):
        first = c["body"].strip().splitlines()[0] if c["body"].strip() else ""
        text = first.split(":", 1)[1] if ":" in first and not first.lower().startswith("owner status") else first
        if text.strip().lower().startswith("owner status") and (last_status is None or ts(c["at"]) > last_status):
            last_status = ts(c["at"])
    done_since = last_status or now - timedelta(hours=24)
    merged = [m for m in data.get("merged") or [] if ts(m.get("mergedAt")) and ts(m["mergedAt"]) > done_since]
    if not prs and not work and not body_lines(data["body"], "Ready, not opened:"):
        notes.append("Roll call: none, nothing open")
    elif last_rollcall and newest and newest[1] and not any(
            ts(x["updatedAt"]) > last_rollcall for x in data["prs"] + work):
        notes.append("Roll call: do not post, the last one is unanswered and nothing changed. Apply the stale rule.")
    else:
        notes.append("Roll call: due" + (" (last %s ago)" % age(last_rollcall, now) if last_rollcall else ""))
    out += ["", "Notes for the captain:"] + ["- " + n for n in notes]

    risk = ["#%d %s" % (p["number"], p["status"]) for p in queued if p["red"] or "conflicted" in p["status"]]
    risk += ["%s at cap cut-off" % n for n, c in caps.items() if c[0] is not None and c[0] >= q["cutoff"]]
    out += ["", "Draft owner status (check it; add open questions asked in comments without a label, then edit Next):", "```",
            "Owner status, checked %s" % local(now),
            "Needs you: " + ("; ".join("#%d %s (%s)" % (i["number"], i["title"][:60], age(ts(i["createdAt"]), now)) for i in owner) or "nothing"),
            "Done: merged " + (", ".join("#%d %s" % (m["number"], m["title"][:50]) for m in merged)
                               or "nothing since %s" % local(done_since)),
            "In progress: " + ("; ".join("%s #%d %s" % (p["ai"], p["number"], p["status"]) for p in queued) or "nothing"),
            "Stuck or at risk: " + ("; ".join(risk) or "nothing"),
            "Next: " + ("#%d" % queued[0]["number"] if queued else "<fill in>"),
            "```"]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    ap.add_argument("--save")
    ap.add_argument("--from", dest="src")
    ap.add_argument("--now")
    a = ap.parse_args()
    root = repo_root()
    cfg, cfg_path = load_config(root, a.config)
    if not cfg["queue"]["issue"]:
        die("set queue.issue (the queue issue number) in %s" % (cfg_path or "docs/workflow.json"))
    if not cfg["queue"]["ais"]:
        die("list the AI names in queue.ais in %s" % (cfg_path or "docs/workflow.json"))
    now = ts(a.now) if a.now else datetime.now(timezone.utc)
    if a.src:
        with open(a.src, encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = gather(cfg, root, now)
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
    print(build(cfg, root, data, now))
    return 0


if __name__ == "__main__":
    sys.exit(main())
