#!/usr/bin/env python3
"""Gate: run the project's checks for what changed, print PASS or FAIL plus the last 60 lines.

Run from anywhere inside the repo:
  python <skill>/scripts/gate.py              Tier 0, before every push
  python <skill>/scripts/gate.py --tier 1     PR gate (CI)
  python <skill>/scripts/gate.py --tier 2 --all   nightly / before release
  python <skill>/scripts/gate.py --list       show what would run, run nothing
Steps come from docs/workflow.json -> gate.steps. Exit code 0 = PASS, 1 = FAIL, 2 = setup error.
"""
import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wf_common import areas_for, changed_files, die, load_config, match_any, parse_areas, repo_root  # noqa: E402

TAIL = 60


def quote(s):
    return '"%s"' % s if any(c in s for c in ' &()[]{}^=;!\'+,`~') else s


def plan(cfg, root, tier, files, everything):
    areas = parse_areas(os.path.join(root, cfg["areas_file"]))
    touched, unmapped, hot = (areas, [], []) if everything else areas_for(files, areas)
    docs_only = bool(files) and not everything and all(match_any(f, cfg["docs_globs"]) for f in files)
    tests = []
    for a in touched:
        tests += [t for t in a["tests"] if t not in tests]
    steps = []
    for s in cfg["gate"]["steps"]:
        name, cmd = s.get("name") or s.get("run", "step"), s.get("run")
        if not cmd:
            die("gate step %r has no 'run'" % name)
        why = None
        if int(s.get("tier", 0)) > tier:
            why = "tier %s" % s.get("tier")
        elif docs_only and s.get("skip_docs_only", True):
            why = "docs only"
        elif s.get("when") and not everything and not any(match_any(f, s["when"]) for f in files):
            why = "no matching change"
        elif "{tests}" in cmd and not tests:
            why = "no area tests"
        elif "{files}" in cmd and not files:
            why = "no files"
        if why is None:
            cmd = (cmd.replace("{tests}", " ".join(quote(t) for t in tests))
                      .replace("{areas}", ",".join(a["name"] for a in touched))
                      .replace("{files}", " ".join(quote(f) for f in files)))
        steps.append({"name": name, "cmd": cmd, "skip": why, "timeout": s.get("timeout")})
    return steps, touched, unmapped, hot, docs_only


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", type=int, default=0)
    ap.add_argument("--base", help="base branch or ref (default: config 'base')")
    ap.add_argument("--all", action="store_true", help="treat every area as changed")
    ap.add_argument("--files", nargs="*", help="use these changed files instead of asking git")
    ap.add_argument("--list", action="store_true", help="print the plan, run nothing")
    ap.add_argument("--config")
    a = ap.parse_args()

    root = repo_root()
    cfg, cfg_path = load_config(root, a.config)
    if not cfg["gate"]["steps"]:
        die("no gate steps: add gate.steps to %s" % (cfg_path or "docs/workflow.json"))
    if a.files is not None:
        files = sorted({f.replace("\\", "/") for f in a.files})
    elif a.all:
        files = []
    else:
        _, files = changed_files(root, a.base or cfg["base"], cfg["source_roots"])

    steps, touched, unmapped, hot, docs_only = plan(cfg, root, a.tier, files, a.all)
    scope = "all areas" if a.all else "%d files changed, areas: %s%s%s" % (
        len(files), ", ".join(t["name"] for t in touched) or "none",
        "; not in any area: %d" % len(unmapped) if unmapped else "",
        "; hot files: " + ", ".join(hot) if hot else "")
    if docs_only:
        scope += "; docs only"

    if a.list:
        print("Gate tier %d plan (%s)" % (a.tier, scope))
        for s in steps:
            print(("  skip %-14s (%s)" % (s["name"], s["skip"])) if s["skip"] else ("  run  %-14s %s" % (s["name"], s["cmd"])))
        return 0
    if not files and not a.all:
        print("PASS tier %d: nothing changed against base" % a.tier)
        return 0

    done, start = [], time.time()
    for s in steps:
        if s["skip"]:
            continue
        t0 = time.time()
        try:
            p = subprocess.run(s["cmd"], shell=True, cwd=root, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=s["timeout"])
            out, code = p.stdout.decode("utf-8", "replace"), p.returncode
        except subprocess.TimeoutExpired as e:
            out = (e.output or b"").decode("utf-8", "replace") + "\n[timed out after %ss]" % s["timeout"]
            code = "timeout"
        secs = time.time() - t0
        if code != 0:
            lines = out.splitlines()
            print("FAIL tier %d at %s (exit %s, %.0fs) | %s" % (a.tier, s["name"], code, secs, scope))
            print("--- last %d of %d lines ---" % (min(TAIL, len(lines)), len(lines)))
            print("\n".join(lines[-TAIL:]))
            return 1
        done.append("%s %.0fs" % (s["name"], secs))
    skipped = ["%s (%s)" % (s["name"], s["skip"]) for s in steps if s["skip"]]
    print("PASS tier %d in %.0fs: %s" % (a.tier, time.time() - start, ", ".join(done) or "no steps ran"))
    print("  %s%s" % (scope, " | skipped: " + ", ".join(skipped) if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
