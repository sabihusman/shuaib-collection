"""Shared helpers for the multi-ai-workflow scripts. Python 3.8+, standard library only."""
import json
import os
import re
import subprocess
import sys

VERSION = "2026-12-18a"  # keep in step with the "Skill version" line in SKILL.md

DEFAULTS = {
    "base": "main",
    "areas_file": "docs/AREAS.md",
    "codemap_file": "docs/CODEMAP.md",
    "docs_globs": ["docs/**", "**/*.md"],
    "source_roots": [],
    "codemap": {
        "depth": 2,
        "exclude": [".git/**", "node_modules/**", "dist/**", "build/**", "out/**",
                    ".venv/**", "venv/**", "vendor/**", "coverage/**", "**/__pycache__/**"],
        "key_files": [],
    },
    "gate": {"steps": []},
    "queue": {
        "issue": None,
        "standing_issues": [],
        "ais": [],
        "cap": 3,
        "size_lines": 400,
        "stale_hours": 4,
        "stuck_hours": 2,
        "gate_budget_min": 10,
        "cutoff": 90,
        "taper": 75,
        "main_fix_labels": ["broken-main", "p0"],
        "needs_owner_label": "needs-owner",
        "owner_status_issue": None,
        "captain": None,
        "slot_hours": 2,
    },
}


def die(msg, code=2):
    print("ERROR: " + msg)
    sys.exit(code)


def run(args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace").strip().splitlines()
        die("command failed: %s\n%s" % (" ".join(args), "\n".join(err[-10:])))
    return p


def git(args, cwd, check=True):
    return run(["git"] + args, cwd=cwd, check=check)


def split_z(raw):
    """Split NUL-separated git output; normalise separators; drop blanks."""
    out = []
    for part in raw.decode("utf-8", "replace").split("\0"):
        part = part.strip().replace("\\", "/")
        if part:
            out.append(part)
    return out


def repo_root(start=None):
    p = git(["rev-parse", "--show-toplevel"], cwd=start or os.getcwd(), check=False)
    if p.returncode != 0:
        die("not inside a git repository")
    return p.stdout.decode("utf-8").strip()


def _merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(root, path=None):
    """Read docs/workflow.json (or the given path) over the defaults."""
    path = path or os.path.join(root, "docs", "workflow.json")
    if not os.path.exists(path):
        return _merge(DEFAULTS, {}), None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as e:
        die("%s is not valid JSON: %s" % (path, e))
    data.pop("_comment", None)
    return _merge(DEFAULTS, data), path


_glob_cache = {}


def glob_re(pattern):
    """Glob to regex. `**` spans folders, `*` and `?` stay inside one. A trailing `/` means the whole folder."""
    if pattern in _glob_cache:
        return _glob_cache[pattern]
    p = pattern.strip().replace("\\", "/")
    if p.startswith("./"):
        p = p[2:]
    if p.endswith("/"):
        p += "**"
    out, i = "", 0
    while i < len(p):
        if p.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif p.startswith("**", i):
            out += ".*"
            i += 2
        elif p[i] == "*":
            out += "[^/]*"
            i += 1
        elif p[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(p[i])
            i += 1
    rx = re.compile("^" + out + "$")
    _glob_cache[pattern] = rx
    return rx


def match_any(path, globs):
    return any(glob_re(g).match(path) for g in globs)


def _cells(text):
    text = re.sub(r"<br\s*/?>", ",", text).replace("`", "")
    items = [c.strip() for c in re.split(r"[,;]", text)]
    return [c for c in items if c and c.lower() not in ("-", "none", "n/a", "—")]


def parse_areas(path):
    """Read the first markdown table in AREAS: area, paths, entry point, tests, hot files."""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        rows = [l.strip() for l in f if l.strip().startswith("|")]
    if len(rows) < 2:
        return []

    def split_row(r):
        return [c.strip() for c in r.strip("|").split("|")]

    head = [h.lower() for h in split_row(rows[0])]

    def col(*words):
        for i, h in enumerate(head):
            if any(w in h for w in words):
                return i
        return None

    ci = {"name": col("area"), "paths": col("path", "folder", "glob"), "entry": col("entry"),
          "tests": col("test"), "hot": col("hot")}
    if ci["name"] is None or ci["paths"] is None:
        die("%s: table needs at least an Area column and a Paths/Folder column" % path)
    areas = []
    for r in rows[1:]:
        cells = split_row(r)
        if all(re.fullmatch(r":?-+:?", c or "-") for c in cells):
            continue
        get = lambda k: _cells(cells[ci[k]]) if ci[k] is not None and ci[k] < len(cells) else []
        name = cells[ci["name"]].replace("`", "").strip() if ci["name"] < len(cells) else ""
        if name:
            areas.append({"name": name, "paths": get("paths"), "entry": get("entry"),
                          "tests": get("tests"), "hot": get("hot")})
    return areas


def areas_for(files, areas):
    """Return (touched areas in table order, files in no area, hot files touched)."""
    touched, unmapped, hot = [], [], []
    hot_globs = [g for a in areas for g in a["hot"]]
    for f in files:
        hit = [a for a in areas if match_any(f, a["paths"])]
        if not hit:
            unmapped.append(f)
        for a in hit:
            if a not in touched:
                touched.append(a)
        if hot_globs and match_any(f, hot_globs):
            hot.append(f)
    touched.sort(key=areas.index)
    return touched, unmapped, hot


def resolve_base(root, base):
    candidates = [base] if "/" in base else ["origin/" + base, base]
    for ref in candidates:
        p = git(["merge-base", "HEAD", ref], cwd=root, check=False)
        if p.returncode == 0:
            return ref, p.stdout.decode().strip()
    die("cannot find base branch %s (tried %s); fetch it or pass --base" % (base, ", ".join(candidates)))


def changed_files(root, base, source_roots):
    """Files changed against the merge base: committed, staged, unstaged, plus new untracked files."""
    ref, mb = resolve_base(root, base)
    files = set(split_z(git(["diff", "--name-only", "-z", mb], cwd=root).stdout))
    untracked = split_z(git(["ls-files", "--others", "--exclude-standard", "-z"], cwd=root).stdout)
    if source_roots:
        untracked = [f for f in untracked if match_any(f, source_roots)]
    files.update(untracked)
    return ref, sorted(files)
