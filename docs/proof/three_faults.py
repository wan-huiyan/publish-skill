#!/usr/bin/env python3
"""A loose SKILL.md becomes an installable repo, then each of the three layout faults
is put in, one at a time, and checked with check_repo.py.

    python3 docs/proof/three_faults.py > docs/proof/three-faults.txt
    python3 docs/proof/three_faults.py --svg docs/proof/three-faults.svg < docs/proof/three-faults.txt

Everything happens in a temporary folder. The skill, owner and repo are invented.
The script writes the repo layout itself; it does not show a model doing it.
Needs python3, git and the `claude` command (no login).
Exit 0 = the good repo passed and each fault failed for its own reason, 1 = not so,
2 = could not check.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "plugins/publish-skill/scripts/check_repo.py"
NAME, SLUG = "hello-notes", "example-owner/hello-notes"
MARKET = "example-hello-notes"
SKILL = f"""---
name: {NAME}
description: Turns rough notes into a short summary. Use when asked to "summarise my notes".
---

Summarise the notes in five lines or fewer.
"""
PLUGIN_LINES = [f"claude plugin marketplace add {SLUG}", f"claude plugin install {NAME}@{MARKET}"]
CLONE_LINES = [f"git clone --depth 1 https://github.com/{SLUG}.git /tmp/{NAME}",
               f"mkdir -p ~/.claude/skills && cp -R /tmp/{NAME}/plugins/{NAME}/skills/{NAME} ~/.claude/skills/{NAME}"]


def readme(install):
    blocks = "\n\n".join("```bash\n" + "\n".join(lines) + "\n```" for lines in (install, CLONE_LINES))
    return f"# {NAME}\n\n## Install\n\n{blocks}\n"


def package(loose, repo):
    """The layout in references/repo-layout.md, made from one loose SKILL.md."""
    plugin = repo / "plugins" / NAME
    (plugin / "skills" / NAME).mkdir(parents=True)
    (plugin / ".claude-plugin").mkdir()
    (repo / ".claude-plugin").mkdir()
    shutil.copy(loose, plugin / "skills" / NAME / "SKILL.md")
    about = "Turns rough notes into a short summary."
    (plugin / ".claude-plugin/plugin.json").write_text(json.dumps(
        {"name": NAME, "version": "1.0.0", "description": about}, indent=2))
    (repo / ".claude-plugin/marketplace.json").write_text(json.dumps(
        {"name": MARKET, "owner": {"name": "Example Owner"}, "description": about, "plugins": [
            {"name": NAME, "source": f"./plugins/{NAME}", "description": about, "version": "1.0.0"}]}, indent=2))
    (repo / "README.md").write_text(readme(PLUGIN_LINES))


def wrong_command(repo):
    (repo / "README.md").write_text(readme([f"claude skill install {SLUG}"]))


def marketplace_at_root(repo):
    (repo / ".claude-plugin/marketplace.json").rename(repo / "marketplace.json")


def wrong_source(repo):
    path = repo / ".claude-plugin/marketplace.json"
    data = json.loads(path.read_text())
    data["plugins"][0]["source"] = "./"
    path.write_text(json.dumps(data, indent=2))


FAULTS = [
    ("Fault 1: the README uses a command that does not exist", wrong_command, "no such command"),
    ("Fault 2: marketplace.json is at the repo root", marketplace_at_root, "Marketplace file not found"),
    ('Fault 3: "source" is "./" while the skill is under plugins/', wrong_source, "Claude finds no skill"),
]


def tree(folder):
    return ["    " + str(p.relative_to(folder)) for p in sorted(folder.rglob("*")) if p.is_file()]


def check(repo):
    done = subprocess.run([sys.executable, str(CHECK), str(repo), "--slug", SLUG, "--no-versions", "--json"],
                          capture_output=True, text=True, timeout=300)
    if not done.stdout.startswith("{"):
        raise RuntimeError(f"check_repo gave no report (exit {done.returncode}): {done.stderr[-300:]}")
    return done.returncode, json.loads(done.stdout)["install"]


def shorten(text, temp):
    """Temporary paths differ on every run and name this machine's folders."""
    text = re.sub(r"(?:/private)?" + re.escape(str(temp).removeprefix("/private")) + r"\S*/", "<tmp>/", text)
    text = re.sub(r"(?:/private)?/(?:var/folders|tmp/check-repo-)\S*/", "<tmp>/", text)
    return re.sub(r"(Marketplace file not found at ).*", r"\1<tmp>/...", text)


def report(code, rows, temp):
    out = []
    for row in rows:
        out.append(f"  {row['status']:4}  {row['command']}")
        if row["status"] == "FAIL":
            out.append("        " + shorten(row["note"], temp))
    return out + [f"  exit code {code}"]


def run():
    with tempfile.TemporaryDirectory(prefix="three-faults-") as temp:
        temp = Path(temp).resolve()
        loose = temp / "loose" / "SKILL.md"
        loose.parent.mkdir()
        loose.write_text(SKILL)
        good = temp / "good"
        package(loose, good)
        repos = [good]
        for number, (_, break_it, _) in enumerate(FAULTS):
            repo = temp / f"fault-{number + 1}"
            shutil.copytree(good, repo)
            break_it(repo)
            repos.append(repo)
        with ThreadPoolExecutor(len(repos)) as pool:
            results = list(pool.map(check, repos))
        validate = subprocess.run(["claude", "plugin", "validate", str(repos[3])],
                                  capture_output=True, text=True, timeout=120)

        print("Start: one loose file\n    SKILL.md")
        print("\nPackaged as a repo")
        print("\n".join(tree(good)))
        print("\n$ check_repo.py good-repo")
        code, rows = results[0]
        print("\n".join(report(code, rows, temp)))
        right = code == 0 and len(rows) == 4 and all(r["status"] == "PASS" for r in rows)
        for (title, _, reason), (code, rows) in zip(FAULTS, results[1:]):
            print(f"\n{title}")
            print("\n".join(report(code, rows, temp)))
            failed = [r for r in rows if r["status"] == "FAIL"]
            right = right and code == 1 and bool(failed) and all(reason in r["note"] for r in failed)
        print(f"\n`claude plugin validate` on the fault 3 repo: exit {validate.returncode}")
        print("\nRESULT: " + ("the good repo passed and each fault failed for its own reason" if right
                              else "NOT AS EXPECTED"))
        return 0 if right else 1


def svg(text, target):
    """The transcript as a picture whose lines appear one after another, once."""
    lines = []
    for line in text.rstrip("\n").split("\n"):
        indent = " " * (len(line) - len(line.lstrip()) + 4)
        lines += textwrap.wrap(line, 96, subsequent_indent=indent, break_long_words=False,
                               break_on_hyphens=False) or [""]
    height, width = 18, 8 + int(max(len(l) for l in lines) * 7.25) + 16
    rows = []
    for i, line in enumerate(lines):
        colour = ("#7ee787" if line.lstrip().startswith(("PASS ", "RESULT:")) else
                  "#ff7b72" if line.lstrip().startswith("FAIL ") else
                  "#f2cc60" if line.startswith(("Fault", "$", "Start", "Packaged")) else "#c9d1d9")
        rows.append(f'<text x="12" y="{24 + i * height}" fill="{colour}" style="animation-delay:{i * 0.12:.2f}s" '
                    f'xml:space="preserve">{escape(line)}</text>')
    style = ("<style>@keyframes show{from{opacity:0}to{opacity:1}}"
             "text{animation:show .01s backwards}"
             "@media (prefers-reduced-motion:reduce){text{animation:none}}</style>\n")
    Path(target).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{len(lines) * height + 24}" '
        f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12">\n'
        + style + f'<rect width="100%" height="100%" rx="8" fill="#0d1117"/>\n' + "\n".join(rows) + "\n</svg>\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--svg"] and len(sys.argv) == 3:
        transcript = sys.stdin.read()
        if "RESULT:" not in transcript:
            sys.exit("could not check: no finished transcript on standard input")
        svg(transcript, sys.argv[2])
        sys.exit(0)
    if sys.argv[1:]:
        sys.exit(__doc__)
    if not (shutil.which("claude") and shutil.which("git")):
        print("could not check: `claude` or `git` is not installed", file=sys.stderr)
        sys.exit(2)
    try:
        sys.exit(run())
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as error:
        print(f"could not check: {error}", file=sys.stderr)
        sys.exit(2)
