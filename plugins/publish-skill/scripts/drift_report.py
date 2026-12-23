#!/usr/bin/env python3
"""drift_report.py - which copies of your skills differ from their repos?

    drift_report.py --repos ~/code/skill-a ~/code/skill-b [--installed ~/.claude/skills] [--json]

Read-only: it opens files and prints. It never copies, commits, pushes or deletes.

It compares each installed skill with the repo copy of the same name (the `name:` in
SKILL.md), and repo copies with each other, so a bundle that ships an old copy shows up.
It does not fetch: pull your checkouts first, or the comparison is with what you have.

Exit codes: 0 nothing differs; 1 something differs; 2 a folder is missing or nothing
could be compared.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", ".claude-plugin", "node_modules", "__pycache__"}
SKIP_FILES = {".DS_Store"}


def walk(folder):
    for base, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name not in SKIP_FILES:
                yield Path(base) / name


def meta(skill_md):
    """(name, version) from the frontmatter; the folder name if there is no name."""
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    block = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    values = {}
    for key in ("name", "version"):
        hit = block and re.search(rf"(?m)^{key}:[ \t]*(.+)$", block.group(1))
        values[key] = hit.group(1).strip().strip("\"'") if hit else None
    return values["name"] or skill_md.parent.name, values["version"]


def digests(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in walk(folder) if p.is_file()}


def difference(installed, repo):
    """Files that differ, as short phrases. Files only the repo has count too."""
    a, b = digests(installed), digests(repo)
    out = [f"changed {f}" for f in sorted(a.keys() & b.keys()) if a[f] != b[f]]
    out += [f"only installed {f}" for f in sorted(a.keys() - b.keys())]
    out += [f"only in repo {f}" for f in sorted(b.keys() - a.keys())]
    return out


def report(installed_root, repo_roots):
    copies = {}
    for root in repo_roots:
        for path in walk(root):
            if path.name == "SKILL.md" and "tests" not in path.relative_to(root).parts:
                name, version = meta(path)
                copies.setdefault(name, []).append({"folder": path.parent, "version": version})

    rows = []
    if installed_root and installed_root.is_dir():
        for folder in sorted(p for p in installed_root.iterdir() if p.is_dir()):
            skill_md = folder / "SKILL.md"
            if not skill_md.is_file():
                if folder.name in copies:
                    rows.append({"status": "NOT LOADED", "skill": folder.name, "where": str(folder),
                                 "detail": ["no SKILL.md at the top of this folder"]})
                continue
            name, version = meta(skill_md)
            if name not in copies:
                continue
            real = Path(os.path.realpath(folder))
            for copy in copies[name]:
                repo = Path(os.path.realpath(copy["folder"]))
                row = {"skill": name, "where": str(copy["folder"]), "installed": version,
                       "repo": copy["version"], "detail": []}
                if real == repo:
                    row["status"] = "SAME FOLDER"
                else:
                    row["detail"] = difference(folder, copy["folder"])
                    row["status"] = "DIFFERS" if row["detail"] else "IN SYNC"
                rows.append(row)

    for name, found in sorted(copies.items()):
        texts = {hashlib.sha256((c["folder"] / "SKILL.md").read_bytes()).hexdigest() for c in found}
        if len(texts) > 1:
            rows.append({"status": "COPIES DIFFER", "skill": name, "where": "",
                         "detail": [f"{c['version'] or 'no version'}  {c['folder']}" for c in found]})
    return rows, len(copies)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repos", nargs="+", required=True, help="local checkouts to compare with")
    parser.add_argument("--installed", default="~/.claude/skills", help="installed skills folder")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    roots = [Path(r).expanduser() for r in args.repos]
    missing = [str(r) for r in roots if not r.is_dir()]
    if missing:
        print("drift_report: no such folder: " + ", ".join(missing), file=sys.stderr)
        return 2
    installed = Path(args.installed).expanduser()
    rows, total = report(installed, roots)
    if not total:
        print("drift_report: no SKILL.md found in those folders", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        if not installed.is_dir():
            print(f"(no installed skills folder at {installed}; comparing repo copies only)")
        for row in rows:
            versions = ""
            if "installed" in row:
                versions = f"  installed {row['installed'] or '?'}, repo {row['repo'] or '?'}"
            print(f"{row['status']:14} {row['skill']}{versions}  {row['where']}".rstrip())
            for line in row["detail"][:12]:
                print(f"               {line}")
        if not rows:
            print(f"{total} skill(s) in the repos; none installed, and no two copies differ")
    return 1 if any(r["status"] in ("DIFFERS", "COPIES DIFFER", "NOT LOADED") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
